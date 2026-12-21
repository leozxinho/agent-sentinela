#!/usr/bin/env python3
"""Base de conhecimento do repositório (.sentinela/codekb/): inventário determinístico e deriva arquitetural.

Uso (na raiz do projeto):
  codekb.py gerar      escreve .sentinela/codekb/inventario.md e meta.json (stack, estrutura, entradas, rotas,
                       testes, grafo de dependências entre módulos); não toca em arquitetura.md, que é do modelo
  codekb.py status     atual | desatualizada (arquivos mudados desde o commit da base) | ausente, e a
                       DERIVA ARQUITETURAL: dependências entre módulos que surgiram ou sumiram desde a base
  codekb.py grafo      só o grafo atual de dependências entre módulos (mermaid)
  codekb.py regras     confere o grafo atual contra .sentinela/arquitetura.yml (dependências permitidas e
                       proibidas entre módulos, com o motivo ou o ADR) e reprova SEMPRE ciclo entre módulos,
                       mesmo sem o arquivo; serve de gate em CI e pre-commit
  codekb.py metricas   acoplamento por módulo (Ca: quem depende dele; Ce: de quem ele depende; instabilidade
                       Ce/(Ca+Ce)), ciclos, módulos órfãos e módulos sem teste, comparados com a última base
                       (o histórico fica em .sentinela/codekb/historico.jsonl, gravado a cada `gerar`)
  codekb.py propor-regras [--gravar]
                       rascunho de arquitetura.yml a partir das dependências atuais; dependências suspeitas
                       (núcleo dependendo de fora, aplicação dependendo de borda, ciclos) ficam de fora e
                       comentadas. --gravar só cria o arquivo se ele não existir (peça ao usuário antes)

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
       regras -> 0 aprovado (ou sem arquivo e sem ciclo) | 1 violação ou ciclo | 2 arquivo inválido;
       demais -> 0 ok | 1 recusado | 2 erro.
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
            m = modulo_do_alvo(alvo, modulos)
            if m and m != origem:
                arestas.add((origem, m))
                if evidencias is not None:
                    evidencias.setdefault((origem, m), f)
    return modulos, sorted(arestas)


def modulo_do_alvo(alvo, modulos):
    alvo = alvo.replace("\\", "/")
    for m in modulos:
        nome = m.split("/")[-1]
        if (alvo == m or alvo.startswith(m + "/") or alvo.endswith("/" + m) or "/" + m + "/" in alvo
                or alvo.split("/")[0] == nome and m.endswith("/" + nome)):
            return m
    return None


def ciclos(modulos, arestas):
    """Componentes fortemente conexos com mais de um módulo (Tarjan)."""
    viz = defaultdict(list)
    for a, b in arestas:
        viz[a].append(b)
    indice, baixo, pilha, na_pilha, out, cont = {}, {}, [], set(), [], [0]

    def visita(v):
        indice[v] = baixo[v] = cont[0]
        cont[0] += 1
        pilha.append(v)
        na_pilha.add(v)
        for w in viz[v]:
            if w not in indice:
                visita(w)
                baixo[v] = min(baixo[v], baixo[w])
            elif w in na_pilha:
                baixo[v] = min(baixo[v], indice[w])
        if baixo[v] == indice[v]:
            comp = []
            while True:
                w = pilha.pop()
                na_pilha.discard(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                out.append(sorted(comp))

    for v in modulos:
        if v not in indice:
            visita(v)
    return sorted(out)


ENTRADA = re.compile(r"(^|/)(main|app|server|index|manage|wsgi|asgi|cli|__main__)\.(py|ts|js|go)$")
# Nomes comuns demais para servir de evidência de uso quando citados só pelo nome do arquivo.
NOME_GENERICO = {"__init__", "index", "main", "app", "server", "utils", "util", "config", "settings", "types",
                 "models", "constants", "helpers", "common", "base", "conftest", "setup"}


def referencias_por_caminho(fontes, raizes, todos):
    """Quem cita um arquivo de módulo pelo caminho ou pelo nome, sem import: scripts chamados por subprocess,
    importlib, hooks, CI ou configuração. Retorna {módulo: (citado fora dele, citado por teste)}."""
    por_nome, por_caminho = defaultdict(set), {}
    for f in fontes:
        if (m := modulo_de(f, raizes)) and not TESTE.search(f):
            por_caminho[f.replace(os.sep, "/")] = m
            por_nome[Path(f).name].add(m)
    contagem = Counter(Path(f).name for f in todos)
    unicos = {n: next(iter(ms)) for n, ms in por_nome.items()
              if len(ms) == 1 and contagem[n] == 1 and Path(n).stem.lower() not in NOME_GENERICO}
    if not unicos and not por_caminho:
        return {}
    alvo = {**unicos, **por_caminho}
    rx = re.compile(r"(?<![\w.-])(" + "|".join(re.escape(a) for a in sorted(alvo, key=len, reverse=True))
                    + r")(?![\w-])")
    out = defaultdict(lambda: [False, False])
    for f in todos:
        origem, teste = modulo_de(f, raizes), bool(TESTE.search(f))
        for achado in set(rx.findall(ler(f))):
            m = alvo[achado]
            if teste:
                out[m][1] = True
            elif m != origem:
                out[m][0] = True
    return out


def sinais(fontes, raizes, modulos, arestas, todos=None):
    """Métricas de acoplamento, ciclos, módulos órfãos e módulos sem teste. Com `todos` (todos os arquivos do
    repositório), citar um arquivo do módulo pelo caminho ou pelo nome também conta como uso e como teste."""
    ca, ce = Counter(b for _, b in arestas), Counter(a for a, _ in arestas)
    metr = {m: {"ca": ca[m], "ce": ce[m], "i": round(ce[m] / (ca[m] + ce[m]), 2) if ca[m] + ce[m] else None}
            for m in modulos}
    testados, com_entrada = set(), set()
    for f in fontes:
        m = modulo_de(f, raizes)
        if m and (ENTRADA.search(f) or any(rx.search(linha) for linha in ler(f).splitlines()[:400]
                                           for rx, _ in ROTAS)):
            com_entrada.add(m)
        if TESTE.search(f):
            if m:
                testados.add(m)
            for alvo in imports(f, ler(f)):
                if (mt := modulo_do_alvo(alvo, modulos)):
                    testados.add(mt)
    refs = referencias_por_caminho(fontes, raizes, todos) if todos else {}
    testados |= {m for m, (_, t) in refs.items() if t}
    orfaos = [m for m in modulos if ca[m] == 0 and m not in com_entrada and not (m in refs and refs[m][0])
              and len(modulos) > 1]
    sem_teste = [m for m in modulos if m not in testados]
    return {"metricas": metr, "ciclos": ciclos(modulos, arestas), "orfaos": orfaos, "sem_teste": sem_teste}


def ler(f):
    try:
        return Path(f).read_text(encoding="utf-8", errors="replace")[:200_000]
    except OSError:
        return ""


def tabela_sinais(sn):
    linhas = ["| Módulo | Ca (dependem dele) | Ce (ele depende) | Instabilidade | Sinais |", "|---|---|---|---|---|"]
    for m, v in sn["metricas"].items():
        marcas = [x for x, cond in (("órfão", m in sn["orfaos"]), ("sem teste", m in sn["sem_teste"]),
                                    ("em ciclo", any(m in c for c in sn["ciclos"]))) if cond]
        inst = "-" if v["i"] is None else f"{v['i']:.2f}"
        linhas.append(f"| {m} | {v['ca']} | {v['ce']} | {inst} | {', '.join(marcas)} |")
    return linhas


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
    sn = sinais(fontes, raizes, modulos, arestas, todos)
    with open(BASE / "historico.jsonl", "a", encoding="utf-8") as h:
        h.write(json.dumps({"data": meta["gerado_em"], "commit": commit, "modulos": len(modulos),
                            "arestas": len(arestas), "ciclos": sn["ciclos"], "orfaos": sn["orfaos"],
                            "sem_teste": sn["sem_teste"], "metricas": sn["metricas"]}, ensure_ascii=False) + "\n")
    tabela = ["| Módulo | Arquivos de código | Arquivos de teste |", "|---|---|---|"]
    tabela += [f"| {m} | {v[0]} | {v[1]} |" for m, v in sorted(por_mod.items())]
    partes = [
        "# Inventário do repositório (gerado por codekb.py; não edite: rode `codekb.py gerar`)",
        f"Commit: `{(commit or 'sem git')[:12]}` · Gerado em {meta['gerado_em']} · {len(todos)} arquivos rastreados",
        "", "## Stack (manifestos e dependências)", *(stack(todos) or ["- nenhum manifesto encontrado"]),
        "", "## Estrutura", f"Raiz de código: {', '.join(r or '.' for r in raizes)}", "", *tabela,
        "", "## Dependências entre módulos", mermaid(modulos, arestas) if modulos else "Sem módulos detectados.",
        "", "## Acoplamento e sinais (Ca: quem depende do módulo; Ce: de quem ele depende; instabilidade Ce/(Ca+Ce))",
        *(tabela_sinais(sn) if modulos else ["Sem módulos detectados."]),
        *([f"Ciclos: {'; '.join(' <-> '.join(c) for c in sn['ciclos'])}"] if sn["ciclos"] else []),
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
        texto = None
    if texto is None:
        fontes = [f for f in arquivos() if Path(f).suffix in CODIGO]
        evid = {}
        modulos, arestas = grafo(fontes, raiz_de_codigo(fontes), evid)
        cs = imprimir_ciclos(ciclos(modulos, arestas), evid)
        print(f"Sem {ARQ_REGRAS}: só ciclos conferidos (rascunho de regras: `codekb.py propor-regras`).")
        print("REPROVADO" if cs else "APROVADO")
        return 1 if cs else 0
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
    cs = imprimir_ciclos(ciclos(modulos, arestas), evid)
    print(f"Regras: {len(lista)} · dependências conferidas: {len(arestas)} · violações: {len(violacoes)}"
          f" · ciclos: {len(cs)}")
    print("REPROVADO" if violacoes or cs else "APROVADO")
    return 1 if violacoes or cs else 0


def imprimir_ciclos(cs, evid):
    for c in cs:
        provas = [f"{a} -> {b} em {evid[(a, b)]}" for (a, b) in sorted(evid) if a in c and b in c]
        print(f"CICLO: {' <-> '.join(c)} ({'; '.join(provas)})")
    return cs


NUCLEO = {"domain", "dominio", "domínio", "entities", "entidades", "core", "model", "models", "modelo", "modelos"}
APLICACAO = {"application", "aplicacao", "aplicação", "usecases", "use_cases", "casos_de_uso", "app_service"}


def propor_regras(gravar):
    fontes = [f for f in arquivos() if Path(f).suffix in CODIGO]
    evid = {}
    modulos, arestas = grafo(fontes, raiz_de_codigo(fontes), evid)
    if not modulos:
        print("Nenhum módulo detectado: nada a propor.")
        return 1
    em_ciclo = {(a, b) for c in ciclos(modulos, arestas) for a, b in arestas if a in c and b in c}
    nucleo = {m for m in modulos if m.split("/")[-1].lower() in NUCLEO}

    def suspeita(a, b):
        nome = a.split("/")[-1].lower()
        if (a, b) in em_ciclo:
            return "faz parte de um ciclo"
        if a in nucleo:
            return "o núcleo (domínio) não deveria depender de outro módulo"
        if nome in APLICACAO and b not in nucleo:
            return "a aplicação deveria depender só do núcleo"
        return None

    hoje = datetime.date.today().isoformat()
    out = [f"# Rascunho gerado por codekb.py propor-regras em {hoje}. Revise com o time antes de versionar.",
           "# Cada módulo pode depender só do que está em pode_depender_de; dependências marcadas SUSPEITA",
           "# ficaram de fora de propósito: decida se corrige o código ou se as libera aqui.", "regras:"]
    n_susp = 0
    for m in modulos:
        deps = sorted(b for a, b in arestas if a == m)
        ok = [b for b in deps if not suspeita(m, b)]
        out.append(f"  - modulo: {m}")
        out.append(f"    pode_depender_de: [{', '.join(ok)}]")
        out.append(f"    motivo: estado em {hoje}" + (" (núcleo)" if m in nucleo else ""))
        for b in deps:
            if (por := suspeita(m, b)):
                n_susp += 1
                out.append(f"    # SUSPEITA: {m} -> {b} em {evid.get((m, b), '?')}: {por}")
    texto = "\n".join(out) + "\n"
    if gravar:
        if ARQ_REGRAS.exists():
            print(f"RECUSADO: {ARQ_REGRAS} já existe; não sobrescrevo.")
            return 1
        ARQ_REGRAS.parent.mkdir(parents=True, exist_ok=True)
        ARQ_REGRAS.write_text(texto, encoding="utf-8")
        print(f"{ARQ_REGRAS} criado: {len(modulos)} módulos, {n_susp} dependência(s) suspeita(s).")
    else:
        print(texto, end="")
    return 0


def cmd_metricas():
    todos = arquivos()
    fontes = [f for f in todos if Path(f).suffix in CODIGO]
    try:
        meta = json.loads((BASE / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        meta = {}
    raizes = meta.get("raizes") or raiz_de_codigo(fontes)
    evid = {}
    modulos, arestas = grafo(fontes, raizes, evid)
    sn = sinais(fontes, raizes, modulos, arestas, todos)
    print("\n".join(tabela_sinais(sn)))
    imprimir_ciclos(sn["ciclos"], evid)
    if sn["orfaos"]:
        print("Órfãos (ninguém importa nem cita pelo caminho e não são ponto de entrada; possível código morto): "
              + ", ".join(sn["orfaos"]))
    if sn["sem_teste"]:
        print(f"Sem teste (nenhum teste importa o módulo nem cita seus arquivos): {', '.join(sn['sem_teste'])}")
    try:
        ultima = json.loads((BASE / "historico.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    except (OSError, ValueError, IndexError):
        ultima = None
    if ultima:
        print(f"Comparado com a base de {ultima['data']}: dependências {ultima['arestas']} -> {len(arestas)}, "
              f"ciclos {len(ultima['ciclos'])} -> {len(sn['ciclos'])}, sem teste {len(ultima['sem_teste'])} -> "
              f"{len(sn['sem_teste'])}")
        for m, v in sn["metricas"].items():
            antes = (ultima.get("metricas") or {}).get(m, {}).get("i")
            if antes is not None and v["i"] is not None and abs(v["i"] - antes) >= 0.2:
                print(f"  {m}: instabilidade {antes:.2f} -> {v['i']:.2f}")
    return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) == 2 or sys.argv[1:] == ["propor-regras", "--gravar"] else ""
    if cmd == "gerar":
        return gerar()
    if cmd == "status":
        return status()
    if cmd == "regras":
        return regras()
    if cmd == "metricas":
        return cmd_metricas()
    if cmd == "propor-regras" or sys.argv[1:] == ["propor-regras", "--gravar"]:
        return propor_regras("--gravar" in sys.argv)
    if cmd == "grafo":
        fontes = [f for f in arquivos() if Path(f).suffix in CODIGO]
        print(mermaid(*grafo(fontes, raiz_de_codigo(fontes))))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
