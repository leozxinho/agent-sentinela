#!/usr/bin/env python3
"""Base de conhecimento do repositório (.sentinela/codekb/): inventário determinístico e deriva arquitetural.

Uso (na raiz do projeto):
  codekb.py gerar      escreve .sentinela/codekb/inventario.md e meta.json (stack, estrutura, entradas, rotas,
                       testes, grafo de dependências entre módulos); não toca em arquitetura.md, que é do modelo
  codekb.py status     atual | desatualizada (arquivos mudados desde o commit da base) | ausente, e a
                       DERIVA ARQUITETURAL: dependências entre módulos que surgiram ou sumiram desde a base
  codekb.py grafo      só o grafo atual de dependências entre módulos (mermaid)
  codekb.py regras     confere o grafo atual contra .sentinela/arquitetura.yml (dependências permitidas e
                       proibidas entre módulos, com o motivo ou o ADR); serve de gate em CI e pre-commit

Módulo = pasta de primeiro nível dentro da raiz de código (src/, app/, lib/, packages/*, services/* ou a raiz).
Imports lidos: Python (absolutos e relativos), JS/TS (relativos, '@/' e '~/'), Go e Java (pelo caminho do pacote).
Formato de .sentinela/arquitetura.yml (módulo como no inventário; '*' vale como curinga):
  regras:
    - modulo: app/domain
      pode_depender_de: []              # lista fechada: qualquer outra dependência reprova
      motivo: domínio não conhece framework nem infraestrutura (ADR-0002)
    - modulo: app/api
      nao_pode_depender_de: [app/infra]
Saída: status -> 0 atual | 1 desatualizada ou com deriva | 2 ausente;
       regras -> 0 aprovado | 1 violação | 2 sem arquivo ou arquivo inválido; demais -> 0 ok | 2 erro.
"""
import datetime
import fnmatch
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(".sentinela") / "codekb"
IGNORAR = {"node_modules", ".git", "dist", "build", ".next", ".nuxt", "coverage", "vendor", ".venv", "venv",
           "__pycache__", ".sentinela", ".terraform", "target", ".idea", ".vscode", ".mypy_cache", ".ruff_cache"}
CODIGO = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".go", ".java", ".kt", ".rb",
          ".php", ".cs", ".rs", ".scala", ".swift"}
TESTE = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|(^|/)test_[^/]+\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$")
MANIFESTOS = ["package.json", "pyproject.toml", "requirements.txt", "go.mod", "pom.xml", "build.gradle",
              "build.gradle.kts", "Cargo.toml", "Gemfile", "composer.json", "*.csproj"]
ROTAS = [
    (re.compile(r"@(?:\w+\.)?(get|post|put|patch|delete)\(\s*[\"']([^\"']+)"), "py/ts decorator"),
    (re.compile(r"\b(?:app|router|r)\.(get|post|put|patch|delete)\(\s*[\"'`]([^\"'`]+)"), "express-like"),
    (re.compile(r"@(Get|Post|Put|Patch|Delete)Mapping\(\s*(?:value\s*=\s*)?\"([^\"]*)"), "spring"),
    (re.compile(r"@(Get|Post|Put|Patch|Delete)\(\s*[\"']([^\"']*)"), "nest"),
    (re.compile(r"\.(HandleFunc|GET|POST|PUT|PATCH|DELETE)\(\s*\"([^\"]+)"), "go"),
]


def git(*args):
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, timeout=60, check=False)
    except OSError:
        return None


def arquivos():
    r = git("ls-files", "-z")
    if r and r.returncode == 0:
        return [f for f in r.stdout.split("\0") if f and not any(p in IGNORAR for p in Path(f).parts)]
    out = []
    for d, subs, nomes in os.walk("."):
        subs[:] = [s for s in subs if s not in IGNORAR and not s.startswith(".")]
        out += [os.path.relpath(os.path.join(d, n)) for n in nomes]
    return out


def raiz_de_codigo(fontes):
    """Pastas que contêm os módulos (src/, app/, lib/... ou a raiz)."""
    tops = Counter(Path(f).parts[0] for f in fontes if len(Path(f).parts) > 1)
    for preferida in ("src", "app", "lib", "internal", "pkg"):
        if tops.get(preferida, 0) >= 2:
            return [preferida]
    multi = [d for d in ("packages", "services", "apps", "modules") if tops.get(d)]
    return multi or [""]


def modulo_de(caminho, raizes):
    partes = Path(caminho).parts
    for r in raizes:
        rp = Path(r).parts if r else ()
        if partes[:len(rp)] == rp and len(partes) > len(rp) + 1:
            return "/".join(partes[:len(rp) + 1])
    return None


def imports(caminho, texto):
    """Caminhos (sem extensão) para onde o arquivo aponta."""
    ext = Path(caminho).suffix
    base = Path(caminho).parent
    alvos = []
    if ext == ".py":
        for m in re.finditer(r"^\s*(?:from\s+(\.*)([\w.]*)\s+import|import\s+([\w.]+))", texto, re.M):
            pontos, nome, simples = m.group(1) or "", m.group(2) or "", m.group(3)
            if simples:
                alvos.append(simples.replace(".", "/"))
            elif pontos:
                pai = base
                for _ in range(len(pontos) - 1):
                    pai = pai.parent
                alvos.append(str(pai / nome.replace(".", "/")) if nome else str(pai))
            else:
                alvos.append(nome.replace(".", "/"))
    elif ext in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"}:
        for m in re.finditer(r"(?:from\s+|import\s*\(\s*|require\(\s*|^\s*import\s+)[\"']([^\"']+)[\"']", texto, re.M):
            alvo = m.group(1)
            if alvo.startswith("."):
                alvos.append(os.path.normpath(str(base / alvo)))
            elif alvo.startswith(("@/", "~/")):
                alvos.append("src/" + alvo[2:])
    elif ext in {".go", ".java", ".kt"}:
        for m in re.finditer(r"^\s*import\s+(?:static\s+)?\"?([\w./]+)\"?", texto, re.M):
            alvos.append(m.group(1).replace(".", "/"))
    return alvos


def grafo(fontes, raizes, evidencias=None):
    """Módulos e dependências entre eles; em `evidencias` (dict), o primeiro arquivo de cada dependência."""
    modulos = sorted({m for f in fontes if (m := modulo_de(f, raizes))})
    arestas = set()
    for f in fontes:
        origem = modulo_de(f, raizes)
        if not origem or TESTE.search(f):
            continue
        try:
            texto = Path(f).read_text(encoding="utf-8", errors="replace")[:200_000]
        except OSError:
            continue
        for alvo in imports(f, texto):
            alvo = alvo.replace("\\", "/")
            for m in modulos:
                nome = m.split("/")[-1]
                if m != origem and (alvo == m or alvo.startswith(m + "/") or alvo.endswith("/" + m)
                                    or "/" + m + "/" in alvo or alvo.split("/")[0] == nome and m.endswith("/" + nome)):
                    arestas.add((origem, m))
                    if evidencias is not None:
                        evidencias.setdefault((origem, m), f)
                    break
    return modulos, sorted(arestas)


def mermaid(modulos, arestas):
    ids = {m: f"m{i}" for i, m in enumerate(modulos)}
    linhas = ["```mermaid", "graph LR"] + [f'  {ids[m]}["{m}"]' for m in modulos]
    linhas += [f"  {ids[a]} --> {ids[b]}" for a, b in arestas]
    return "\n".join(linhas + ["```"])


def stack(todos):
    achados = []
    for f in todos:
        nome = Path(f).name
        if any(Path(nome).match(p) for p in MANIFESTOS) and len(Path(f).parts) <= 3:
            achados.append(f)
    resumo = []
    for f in achados[:12]:
        try:
            texto = Path(f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        deps = []
        if f.endswith("package.json"):
            try:
                d = json.loads(texto)
                deps = sorted({**d.get("dependencies", {}), **d.get("devDependencies", {})})
            except ValueError:
                pass
        elif f.endswith(("requirements.txt",)):
            deps = [re.split(r"[<>=!~\[; ]", li.strip())[0] for li in texto.splitlines()
                    if li.strip() and not li.startswith(("#", "-"))]
        elif f.endswith("pyproject.toml"):
            bloco = re.search(r"dependencies\s*=\s*\[(.*?)\]", texto, re.S)
            deps = re.findall(r"[\"']([A-Za-z0-9_.-]+)", bloco.group(1)) if bloco else []
        elif f.endswith("go.mod"):
            deps = re.findall(r"^\s*([\w.-]+\.[\w./-]+)\s+v", texto, re.M)
        resumo.append(f"- `{f}`" + (f": {', '.join(deps[:25])}" + (" ..." if len(deps) > 25 else "") if deps else ""))
    return resumo


def gerar():
    todos = arquivos()
    fontes = [f for f in todos if Path(f).suffix in CODIGO]
    raizes = raiz_de_codigo(fontes)
    modulos, arestas = grafo(fontes, raizes)
    por_mod = defaultdict(lambda: [0, 0])
    for f in fontes:
        m = modulo_de(f, raizes) or "(raiz)"
        por_mod[m][1 if TESTE.search(f) else 0] += 1
    rotas = []
    for f in fontes:
        if TESTE.search(f):
            continue
        try:
            for n, linha in enumerate(Path(f).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for rx, _ in ROTAS:
                    m = rx.search(linha)
                    if m:
                        rotas.append(f"{m.group(1).upper()} {m.group(2)}  ({f}:{n})")
                        break
        except OSError:
            continue
    entradas = [f for f in todos if re.search(r"(^|/)(main|app|server|index|manage|wsgi|asgi)\.(py|ts|js|go)$", f)
                or Path(f).name.startswith("Dockerfile") or f.startswith(".github/workflows/")
                or Path(f).name in ("docker-compose.yml", "compose.yaml", "Makefile", "Procfile")][:30]
    head = git("rev-parse", "HEAD")
    commit = head.stdout.strip() if head and head.returncode == 0 else None
    BASE.mkdir(parents=True, exist_ok=True)
    meta = {"versao": 1, "gerado_em": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "commit": commit, "raizes": raizes, "modulos": modulos, "arestas": [list(a) for a in arestas],
            "arquivos": len(todos)}
    (BASE / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tabela = ["| Módulo | Arquivos de código | Arquivos de teste |", "|---|---|---|"]
    tabela += [f"| {m} | {v[0]} | {v[1]} |" for m, v in sorted(por_mod.items())]
    partes = [
        "# Inventário do repositório (gerado por codekb.py; não edite: rode `codekb.py gerar`)",
        f"Commit: `{(commit or 'sem git')[:12]}` · Gerado em {meta['gerado_em']} · {len(todos)} arquivos rastreados",
        "", "## Stack (manifestos e dependências)", *(stack(todos) or ["- nenhum manifesto encontrado"]),
        "", "## Estrutura", f"Raiz de código: {', '.join(r or '.' for r in raizes)}", "", *tabela,
        "", "## Dependências entre módulos", mermaid(modulos, arestas) if modulos else "Sem módulos detectados.",
        "", "## Pontos de entrada, build e entrega", *([f"- `{e}`" for e in entradas] or ["- nenhum detectado"]),
        "", f"## Rotas detectadas ({len(rotas)})", *([f"- {r}" for r in rotas[:80]] or ["- nenhuma"]),
        *(["- ..."] if len(rotas) > 80 else []),
    ]
    (BASE / "inventario.md").write_text("\n".join(partes) + "\n", encoding="utf-8")
    print(f"{BASE}/inventario.md e meta.json gerados: {len(modulos)} módulos, {len(arestas)} dependências, "
          f"{len(rotas)} rotas.")
    if not (BASE / "arquitetura.md").is_file():
        print("Falta arquitetura.md (visão do modelo): use a skill base-de-conhecimento.")
    return 0


def status():
    try:
        meta = json.loads((BASE / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("AUSENTE: rode `codekb.py gerar` (e a skill base-de-conhecimento para arquitetura.md).")
        return 2
    todos = arquivos()
    fontes = [f for f in todos if Path(f).suffix in CODIGO]
    modulos, arestas = grafo(fontes, meta.get("raizes") or raiz_de_codigo(fontes))
    antes = {tuple(a) for a in meta.get("arestas", [])}
    novas, sumiram = sorted(set(arestas) - antes), sorted(antes - set(arestas))
    mod_novos = sorted(set(modulos) - set(meta.get("modulos", [])))
    mod_sumiram = sorted(set(meta.get("modulos", [])) - set(modulos))
    mudados = []
    if meta.get("commit"):
        r = git("diff", "--name-only", meta["commit"], "--")
        if r and r.returncode == 0:
            mudados = [f for f in r.stdout.splitlines() if f and not f.startswith(".sentinela/")]
    print(f"Base de {meta.get('gerado_em')} (commit {str(meta.get('commit') or '?')[:12]}).")
    print(f"Arquivos mudados desde a base: {len(mudados)}")
    for titulo, itens in (("Módulos novos", mod_novos), ("Módulos removidos", mod_sumiram),
                          ("DERIVA: dependências novas entre módulos", [f"{a} -> {b}" for a, b in novas]),
                          ("Dependências que sumiram", [f"{a} -> {b}" for a, b in sumiram])):
        if itens:
            print(f"{titulo}: " + "; ".join(itens))
    arq = BASE / "arquitetura.md"
    if not arq.is_file():
        print("arquitetura.md ausente (visão do modelo).")
    desatualizada = bool(mudados or novas or sumiram or mod_novos or mod_sumiram)
    print("DESATUALIZADA" if desatualizada else "ATUAL")
    return 1 if desatualizada else 0


ARQ_REGRAS = Path(".sentinela") / "arquitetura.yml"


def valor_simples(v):
    v = v.split(" #", 1)[0].strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
    return v.strip("'\"")


def ler_regras(texto):
    """Lê o arquivo de regras com PyYAML ou, sem ele, com um leitor do formato documentado."""
    try:
        import yaml
        dados = yaml.safe_load(texto) or {}
        return dados.get("regras") or [] if isinstance(dados, dict) else None
    except ImportError:
        pass
    except Exception:  # noqa: BLE001 - YAML inválido
        return None
    regras, atual = [], None
    for linha in texto.splitlines():
        if not linha.strip() or linha.lstrip().startswith("#") or linha.startswith("regras:"):
            continue
        m = re.match(r"^\s*(-\s+)?(\w+):\s*(.*)$", linha)
        if not m:
            return None
        if m.group(1):
            atual = {}
            regras.append(atual)
        if atual is None:
            return None
        atual[m.group(2)] = valor_simples(m.group(3))
    return regras


def casa(modulo, padroes):
    return any(fnmatch.fnmatch(modulo, p) for p in padroes)


def regras():
    try:
        texto = ARQ_REGRAS.read_text(encoding="utf-8")
    except OSError:
        print(f"Sem {ARQ_REGRAS}: nenhuma regra de arquitetura declarada (formato em `codekb.py` sem argumentos).")
        return 2
    lista = ler_regras(texto)
    if lista is None or not isinstance(lista, list):
        print(f"ERRO: {ARQ_REGRAS} inválido (esperado: regras: [ {{modulo, pode_depender_de | nao_pode_depender_de}} ]).")
        return 2
    fontes = [f for f in arquivos() if Path(f).suffix in CODIGO]
    evid = {}
    meta_raizes = None
    try:
        meta_raizes = json.loads((BASE / "meta.json").read_text(encoding="utf-8")).get("raizes")
    except (OSError, ValueError):
        pass
    modulos, arestas = grafo(fontes, meta_raizes or raiz_de_codigo(fontes), evid)
    violacoes, avisos = [], []
    for i, regra in enumerate(lista, 1):
        if not isinstance(regra, dict) or not regra.get("modulo"):
            print(f"ERRO: regra {i} sem 'modulo'.")
            return 2
        alvo = str(regra["modulo"])
        permitidas = regra.get("pode_depender_de")
        proibidas = regra.get("nao_pode_depender_de")
        if permitidas is None and proibidas is None:
            print(f"ERRO: regra {i} ({alvo}) sem pode_depender_de nem nao_pode_depender_de.")
            return 2
        permitidas = [permitidas] if isinstance(permitidas, str) and permitidas else permitidas
        proibidas = [proibidas] if isinstance(proibidas, str) and proibidas else proibidas
        if not any(fnmatch.fnmatch(m, alvo) for m in modulos):
            avisos.append(f"regra {i}: módulo '{alvo}' não existe (módulos: {', '.join(modulos) or 'nenhum'})")
        motivo = f" ({regra['motivo']})" if regra.get("motivo") else ""
        for a, b in arestas:
            if not fnmatch.fnmatch(a, alvo):
                continue
            if (permitidas is not None and not casa(b, permitidas or [])) or (proibidas and casa(b, proibidas)):
                violacoes.append(f"VIOLAÇÃO: {a} -> {b} em {evid.get((a, b), '?')}; regra {i}{motivo}")
    for a in avisos:
        print(f"AVISO: {a}")
    for v in violacoes:
        print(v)
    print(f"Regras: {len(lista)} · dependências conferidas: {len(arestas)} · violações: {len(violacoes)}")
    print("REPROVADO" if violacoes else "APROVADO")
    return 1 if violacoes else 0


def main():
    cmd = sys.argv[1] if len(sys.argv) == 2 else ""
    if cmd == "gerar":
        return gerar()
    if cmd == "status":
        return status()
    if cmd == "regras":
        return regras()
    if cmd == "grafo":
        fontes = [f for f in arquivos() if Path(f).suffix in CODIGO]
        print(mermaid(*grafo(fontes, raiz_de_codigo(fontes))))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
