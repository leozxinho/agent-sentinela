#!/usr/bin/env python3
"""Ponte com o AI-DLC (awslabs/aidlc-workflows): lê os artefatos aprovados lá e confere a entrega.

Só leitura: nunca escreve em aidlc/. Uso (na raiz do projeto):
  ponte-aidlc.py detectar [--json]                 há AI-DLC? espaço e intents, ativo, artefatos encontrados
  ponte-aidlc.py requisitos [--intent X] [--json]  ids aprovados (FR, NFR, US, AC, BR) com o título
  ponte-aidlc.py cobertura [--intent X] [--testes PASTA ...] [--json]
        traceability.json: GAP e ORPHAN viram FALHA; Deferred listado; ids sem nenhum teste que os cite
        (FR-1, FR1, AC1.2.1 em nome, docstring ou comentário) viram AVISO

Layout lido: aidlc/active-space, aidlc/spaces/<espaço>/intents/active-intent e
aidlc/spaces/<espaço>/intents/<intent>/**/*.md e **/traceability.json.
Saída: detectar -> 0 encontrado | 1 sem AI-DLC; cobertura -> 0 sem FALHA | 1 com FALHA; 2 erro de uso.
"""
import json
import os
import re
import sys
from pathlib import Path

RAIZ = Path("aidlc")
ID = re.compile(r"\b(FR|NFR|US|AC|BR)-?(\d+(?:\.\d+)*)\b")
DEFINICAO = re.compile(r"^\s*(?:#{1,6}\s+|[-*]\s+|\|\s*)\**\s*(FR|NFR|US|AC|BR)-?(\d+(?:\.\d+)*)\**\s*[:|.\-–)]?\s*(.*)")
EXT_TESTE = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".java", ".kt", ".rb", ".cs", ".feature"}
TESTE = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|test_[^/]+\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$|\.feature$")


def ler(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def espaco_ativo():
    return ler(RAIZ / "active-space") or "default"


def intents():
    out = {}
    for esp in sorted((RAIZ / "spaces").glob("*")) if (RAIZ / "spaces").is_dir() else []:
        for d in sorted((esp / "intents").glob("*")):
            if d.is_dir():
                out[f"{esp.name}/{d.name}"] = d
    return out


def escolher(nome):
    todos = intents()
    if not todos:
        sair("ERRO: nenhum intent do AI-DLC em aidlc/spaces/*/intents/.", 1)
    if nome:
        alvo = next((d for k, d in todos.items() if k == nome or k.endswith("/" + nome)), None)
        if not alvo:
            sair(f"ERRO: intent '{nome}' não encontrado. Há: {', '.join(todos)}", 2)
        return alvo
    esp = espaco_ativo()
    ativo = ler(RAIZ / "spaces" / esp / "intents" / "active-intent")
    if ativo and (RAIZ / "spaces" / esp / "intents" / ativo).is_dir():
        return RAIZ / "spaces" / esp / "intents" / ativo
    return list(todos.values())[-1]


def norm(tipo, num):
    return f"{tipo}{num}"


def requisitos(intent):
    ids = {}
    for md in sorted(intent.rglob("*.md")):
        if md.name.endswith(("-questions.md", "memory.md")):
            continue
        for linha in ler(md).splitlines():
            m = DEFINICAO.match(linha)
            if m:
                chave = norm(m.group(1), m.group(2))
                ids.setdefault(chave, {"id": chave, "titulo": m.group(3).strip(" *|")[:100],
                                       "arquivo": str(md)})
    return ids


def traceabilidade(intent):
    linhas = []
    for f in sorted(intent.rglob("traceability.json")):
        try:
            d = json.loads(ler(f))
        except ValueError:
            linhas.append({"arquivo": str(f), "status": "INVALIDO", "id": "-", "target": "JSON inválido"})
            continue
        for grupo in ("coverage", "reverse"):
            for e in d.get(grupo) or []:
                linhas.append({"arquivo": str(f), "grupo": grupo, "id": e.get("id"), "status": e.get("status"),
                               "target": e.get("target")})
    return linhas


def citados_em_testes(pastas):
    citados = set()
    for raiz in pastas:
        for d, subs, nomes in os.walk(raiz):
            subs[:] = [s for s in subs if s not in {"node_modules", ".git", ".venv", "venv", "dist", "build", "aidlc"}]
            for n in nomes:
                f = os.path.join(d, n)
                if Path(n).suffix in EXT_TESTE and TESTE.search(f.replace(os.sep, "/")):
                    citados |= {norm(t, num) for t, num in ID.findall(ler(f).replace("_", "."))}
    return citados


def sair(msg, codigo):
    print(msg)
    sys.exit(codigo)


def main():
    args = sys.argv[1:]
    if not args:
        sair(__doc__, 2)
    cmd, resto = args[0], args[1:]
    como_json = "--json" in resto
    resto = [a for a in resto if a != "--json"]
    nome, testes = None, []
    while resto:
        a = resto.pop(0)
        if a == "--intent" and resto:
            nome = resto.pop(0)
        elif a == "--testes" and resto:
            testes.append(resto.pop(0))
        else:
            sair(__doc__, 2)
    if cmd == "detectar":
        if not RAIZ.is_dir():
            sair("Sem AI-DLC neste projeto (pasta aidlc/ ausente).", 1)
        todos = intents()
        info = {"espaco_ativo": espaco_ativo(), "intents": list(todos),
                "ativo": str(escolher(None)) if todos else None}
        if todos:
            alvo = escolher(None)
            info["artefatos"] = sorted(str(p.relative_to(alvo)) for p in alvo.rglob("*.md"))[:60]
            info["traceability"] = [str(p) for p in alvo.rglob("traceability.json")]
        if como_json:
            print(json.dumps(info, ensure_ascii=False, indent=2))
        else:
            print(f"AI-DLC: espaço {info['espaco_ativo']}, intents: {', '.join(todos) or 'nenhum'}; ativo: {info['ativo']}")
            for a in info.get("artefatos", []):
                print(f"  {a}")
        return 0
    intent = escolher(nome)
    reqs = requisitos(intent)
    if cmd == "requisitos":
        if como_json:
            print(json.dumps(list(reqs.values()), ensure_ascii=False, indent=2))
        else:
            print(f"Intent: {intent}  Ids: {len(reqs)}")
            for r in reqs.values():
                print(f"{r['id']}: {r['titulo']}  ({r['arquivo']})")
        return 0
    if cmd == "cobertura":
        trace = traceabilidade(intent)
        falhas = [t for t in trace if t["status"] in ("GAP", "ORPHAN", "INVALIDO")]
        adiados = [t for t in trace if t["status"] == "Deferred"]
        pastas = testes or [p for p in ("tests", "test", "spec", "src", "app", "e2e") if os.path.isdir(p)] or ["."]
        citados = citados_em_testes(pastas)
        sem_teste = [r for k, r in reqs.items() if k.startswith(("FR", "AC", "NFR")) and k not in citados]
        if como_json:
            print(json.dumps({"intent": str(intent), "falhas": falhas, "adiados": adiados,
                              "sem_teste": [r["id"] for r in sem_teste]}, ensure_ascii=False, indent=2))
        else:
            print(f"Intent: {intent}  Ids aprovados: {len(reqs)}  Linhas de rastreabilidade: {len(trace)}")
            for t in falhas:
                print(f"FALHA: {t['id']} {t['status']} ({t.get('target') or 'sem alvo'}) em {t['arquivo']}")
            for t in adiados:
                print(f"ADIADO: {t['id']}: {t.get('target')}")
            for r in sem_teste:
                print(f"AVISO: {r['id']} sem teste que o cite ({r['titulo']})")
            print("REPROVADO" if falhas else "APROVADO")
        return 1 if falhas else 0
    sair(__doc__, 2)


if __name__ == "__main__":
    sys.exit(main())
