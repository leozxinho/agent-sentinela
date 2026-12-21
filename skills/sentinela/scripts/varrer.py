#!/usr/bin/env python3
"""Varredura automática: aplica os padrões dos catálogos de verificação e lista candidatos com arquivo:linha.

Uso (na raiz do projeto):
  varrer.py [--papeis <seleção> | --todos] [--diff [base]] [--sev MIN] [--falhar-em SEV|nunca]
            [--json | --resumo [ARQ] | --sarif ARQ] [caminhos ...]

  --papeis    áreas (como em papeis.py); padrão: a seleção salva, senão todas.
  --diff      só arquivos alterados desde o merge-base com a base (padrão origin/HEAD, main, master).
  caminhos    só estes arquivos/pastas (pre-commit passa os arquivos do commit). Sem caminhos nem --diff:
              arquivos rastreados pelo git (ou a pasta atual fora de um repositório).
  --sev       mostra só a partir desta severidade (padrão LOW).
  --falhar-em sai com 1 se houver candidato desta severidade para cima (padrão HIGH; `nunca` não reprova).
  --json      lista de {id, ids, sev, arquivo, linha, mensagem, trecho}; --sarif grava SARIF 2.1.0.
  --resumo    grava a lista completa (como --json) em ARQ (padrão .sentinela/varredura.json) e imprime só um
              bloco por id: severidade, quantidade, mensagem e até 3 ocorrências. Para o agente: a saída curta
              fica no contexto; o detalhe de um id sai do arquivo (jq/grep) só quando for confirmar.

Fontes: references/verificacoes/padroes.json e, se existir, .sentinela/verificacoes/padroes.json (do projeto).
Aceites: entradas com `id` em .sentinela/ignore.yml (ver aceitos.py). CRITICAL aceito continua reprovando.
São candidatos: o agente confirma cada um lendo o código antes de virar achado no relatório.
Saída: 0 aprovado | 1 reprovado | 2 erro.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import aceitos  # noqa: E402
import papeis  # noqa: E402
import sarif  # noqa: E402

PADROES = papeis.DADOS.parent / "verificacoes" / "padroes.json"
PADROES_PROJETO = Path(".sentinela") / "verificacoes" / "padroes.json"
ORDEM = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
IGNORAR_DIR = {"node_modules", ".git", "dist", "build", ".next", ".nuxt", "coverage", "vendor", ".venv", "venv",
               "__pycache__", ".sentinela", ".terraform", "storybook-static"}
TESTE = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|(^|/)test_[^/]+\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$")


def erro(msg):
    print(f"ERRO: {msg}")
    sys.exit(2)


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=60, check=False)


def carregar_padroes():
    lista = json.loads(PADROES.read_text(encoding="utf-8"))["padroes"]
    if PADROES_PROJETO.is_file():
        try:
            lista += json.loads(PADROES_PROJETO.read_text(encoding="utf-8")).get("padroes", [])
        except ValueError as e:
            erro(f"{PADROES_PROJETO} inválido: {e}")
    for p in lista:
        try:
            p["_re"] = re.compile(p["regex"], re.I if "i" in p.get("flags", "") else 0)
        except (re.error, KeyError) as e:
            erro(f"padrão inválido para {p.get('ids')}: {e}")
    return lista


def arquivos_do_diff(base):
    if base is None:
        base = next((c for c in ("origin/HEAD", "origin/main", "origin/master", "main", "master")
                     if git("rev-parse", "--verify", "-q", "--end-of-options", c).returncode == 0), None)
        if not base:
            erro("nenhuma base encontrada (origin/HEAD, main, master); informe --diff <base>.")
    if base.startswith("-") or git("rev-parse", "--verify", "-q", "--end-of-options", f"{base}^{{commit}}").returncode:
        erro(f"base inválida: {base}")
    mb = git("merge-base", "HEAD", base)
    if mb.returncode:
        erro(f"sem merge-base com {base}")
    alterados = git("diff", "--name-only", "--diff-filter=ACMR", "-z", mb.stdout.strip(), "--")
    soltos = git("ls-files", "--others", "--exclude-standard", "-z")
    return sorted({f for f in (alterados.stdout + soltos.stdout).split("\0") if f})


def listar(caminhos):
    if caminhos:
        for c in caminhos:
            if os.path.isdir(c):
                for d, subs, nomes in os.walk(c):
                    subs[:] = [s for s in subs if s not in IGNORAR_DIR]
                    yield from (os.path.join(d, n) for n in nomes)
            elif os.path.isfile(c):
                yield c
        return
    r = git("ls-files", "-z")
    if r.returncode == 0:
        yield from (f for f in r.stdout.split("\0") if f)
    else:
        yield from listar(["."])


def casa(padrao, caminho):
    nome = os.path.basename(caminho)
    return any(fnmatch.fnmatch(nome, g) or fnmatch.fnmatch(caminho, g) for g in padrao["arquivos"])


def varrer(arquivos, padroes, catalogo):
    achados = []
    for caminho in arquivos:
        caminho = caminho.removeprefix("./")
        if any(parte in IGNORAR_DIR for parte in Path(caminho).parts[:-1]):
            continue
        eh_teste = bool(TESTE.search(caminho))
        aplicaveis = [p for p in padroes if casa(p, caminho) and
                      {"codigo": not eh_teste, "testes": eh_teste}.get(p.get("escopo", "codigo"), True)]
        if not aplicaveis:
            continue
        try:
            if os.path.getsize(caminho) > 1_000_000:
                continue
            dados = Path(caminho).read_bytes()
        except OSError:
            continue
        if b"\0" in dados[:4096]:
            continue
        for n, linha in enumerate(dados.decode("utf-8", errors="replace").splitlines(), 1):
            if len(linha) > 2000:
                continue
            for p in aplicaveis:
                ids = [i for i in p["ids"] if i in catalogo]
                if not ids or not p["_re"].search(linha):
                    continue
                sev = max((catalogo[i]["sev"] for i in ids), key=ORDEM.index)
                achados.append({"id": ids[0], "ids": ids, "sev": sev, "arquivo": caminho, "linha": n,
                                "mensagem": catalogo[ids[0]]["verificacao"], "trecho": linha.strip()[:160]})
    return achados


def main():
    args = sys.argv[1:]
    selecao, base, usar_diff, sev_min, falhar = None, None, False, "LOW", "HIGH"
    como_json, sarif_saida, resumo, caminhos = False, None, None, []
    while args:
        a = args.pop(0)
        if a == "--todos":
            selecao = "todos"
        elif a == "--papeis" or a.startswith("--papeis="):
            selecao = a.split("=", 1)[1] if "=" in a else (args.pop(0) if args else erro("--papeis sem valor"))
        elif a == "--diff":
            usar_diff = True
            if args and not args[0].startswith("-") and not os.path.exists(args[0]):
                base = args.pop(0)
        elif a in ("--sev", "--falhar-em"):
            v = (args.pop(0) if args else "").upper()
            if v not in ORDEM and not (a == "--falhar-em" and v == "NUNCA"):
                erro(f"{a} aceita CRITICAL, HIGH, MEDIUM, LOW" + (" ou nunca" if a == "--falhar-em" else ""))
            sev_min, falhar = (v, falhar) if a == "--sev" else (sev_min, v)
        elif a == "--json":
            como_json = True
        elif a == "--resumo":
            resumo = args.pop(0) if args and args[0].endswith(".json") else str(Path(".sentinela") / "varredura.json")
        elif a == "--sarif":
            sarif_saida = args.pop(0) if args else erro("--sarif sem arquivo")
        elif a.startswith("-"):
            print(__doc__)
            return 2
        else:
            caminhos.append(a)

    d = papeis.carregar()
    if selecao is None:
        salvo = papeis.SALVO
        try:
            selecao = ",".join(json.loads(salvo.read_text(encoding="utf-8")).get("papeis") or []) or "todos"
        except (OSError, ValueError):
            selecao = "todos"
    resolvido = papeis.resolver(d, papeis.ids_da_selecao(d, [selecao]))
    catalogo = {v["id"]: v for c in resolvido["verificacoes"] for v in papeis.verificacoes(c["arquivo"])}

    arquivos = arquivos_do_diff(base) if usar_diff else list(listar(caminhos))
    if usar_diff and caminhos:
        arquivos = [f for f in arquivos if any(f == c or f.startswith(c.rstrip("/") + "/") for c in caminhos)]
    brutos = varrer(arquivos, carregar_padroes(), catalogo)
    regras, erros_regras = aceitos.carregar()
    for e in erros_regras:
        print(f"AVISO: {e}", file=sys.stderr)
    mantidos, aceitos_ = aceitos.filtrar(brutos, regras)
    mostrados = [a for a in mantidos if ORDEM.index(a["sev"]) >= ORDEM.index(sev_min)]
    reprovado = falhar != "NUNCA" and any(ORDEM.index(a["sev"]) >= ORDEM.index(falhar) for a in mantidos)

    if sarif_saida:
        Path(sarif_saida).write_text(json.dumps(sarif.gerar(mostrados, catalogo), ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    if como_json:
        print(json.dumps(mostrados + aceitos_, ensure_ascii=False, indent=2))
    elif resumo:
        Path(resumo).parent.mkdir(parents=True, exist_ok=True)
        Path(resumo).write_text(json.dumps(mostrados + aceitos_, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        grupos = {}
        for a in mostrados:
            grupos.setdefault(a["id"], []).append(a)
        print(f"Áreas: {', '.join(resolvido['rotulos'])}  Arquivos: {len(arquivos)}  Candidatos: {len(mantidos)} "
              f"em {len(grupos)} ids (+{len(aceitos_)} aceitos)  Detalhe: {resumo}")
        for id_, itens in sorted(grupos.items(), key=lambda g: (-ORDEM.index(g[1][0]["sev"]), -len(g[1]), g[0])):
            locais = ", ".join(f"{a['arquivo']}:{a['linha']}" for a in itens[:3])
            print(f"{id_} [{itens[0]['sev']}] x{len(itens)} {itens[0]['mensagem']} | {locais}"
                  + (f" (+{len(itens) - 3})" if len(itens) > 3 else ""))
        print("REPROVADO" if reprovado else "APROVADO")
    else:
        print(f"Áreas: {', '.join(resolvido['rotulos'])}  Arquivos: {len(arquivos)}  "
              f"Candidatos: {len(mantidos)} (+{len(aceitos_)} aceitos)")
        for a in sorted(mostrados, key=lambda x: (-ORDEM.index(x["sev"]), x["arquivo"], x["linha"])):
            extra = (f" (aceite vencido/inválido: {a['aceite_vencido']})" if a.get("aceite_vencido") else
                     f" (aceito pelo usuário: {a['aceito_pelo_usuario']})" if a.get("aceito_pelo_usuario") else "")
            outros = f" [{', '.join(a['ids'][1:])}]" if len(a["ids"]) > 1 else ""
            print(f"{a['arquivo']}:{a['linha']}: {a['id']}{outros} [{a['sev']}] {a['mensagem']}{extra}")
            print(f"    {a['trecho']}")
        if sarif_saida:
            print(f"SARIF: {sarif_saida}")
        print("REPROVADO" if reprovado else "APROVADO")
    return 1 if reprovado else 0


if __name__ == "__main__":
    sys.exit(main())
