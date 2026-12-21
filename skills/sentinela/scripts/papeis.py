#!/usr/bin/env python3
"""Papéis (áreas) do sentinela: resolve a seleção do usuário em etapas, skills e scripts.

Uso (na raiz do projeto):
  papeis.py menu                       JSON pronto para o seletor (AskUserQuestion no Claude Code)
  papeis.py lista                      lista numerada em texto (Kiro e qualquer chat sem seletor)
  papeis.py resolver <seleção>         JSON com papéis, etapas (em ordem), skills, scripts e validações do --dev
  papeis.py resolver <seleção> --curto o mesmo em poucas linhas de texto (para o agente: menos contexto)
  papeis.py salvar <seleção>           grava a seleção em .sentinela/papeis.json (usada quando não dá para perguntar)
  papeis.py salvo                      imprime a seleção salva (ou nada)
  papeis.py verificacoes <seleção> [--sev HIGH]   lista as verificações das áreas (id, sev, texto); --sev filtra pela mínima

<seleção>: ids ou números separados por vírgula ou espaço (ex.: "backend,qa", "3 6"), rótulos do menu
("Desenvolvedor backend"), ou "todos". A etapa 0 (contextualização) entra sempre.
Saída: 0 ok | 2 seleção inválida ou uso inválido.
"""
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

DADOS = Path(__file__).resolve().parent.parent / "references" / "papeis.json"
SALVO = Path(".sentinela") / "papeis.json"
PROJETO = Path(".sentinela") / "verificacoes"  # catálogo extra do projeto: <papel>.md, ids próprios (ex.: proj-001)


def carregar():
    with open(DADOS, encoding="utf-8") as f:
        return json.load(f)


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def ids_da_selecao(d, args):
    """Converte ids, números (ordem do menu), rótulos ou 'todos' em ids de papel. Erro: sai com 2."""
    ordem = list(d["papeis"])
    rotulos = {sem_acento(p["rotulo"]): pid for pid, p in d["papeis"].items()}
    todos_rotulos = {sem_acento(m.get("opcao_todos", "")) for m in d["menu"]} - {""}
    texto = " ".join(args).strip()
    if not texto:
        sair("ERRO: seleção vazia. Use ids, números, rótulos ou 'todos'.")
    pedacos = [p.strip() for p in re.split(r"[,;\n]", texto) if p.strip()]
    if len(pedacos) == 1 and " " in pedacos[0] and sem_acento(pedacos[0]) not in set(rotulos) | todos_rotulos:
        pedacos = pedacos[0].split()
    escolhidos = []
    for p in pedacos:
        chave = sem_acento(p)
        if chave in ("todos", "todas", "all") or chave in todos_rotulos:
            return ordem
        if chave.isdigit() and 1 <= int(chave) <= len(ordem):
            pid = ordem[int(chave) - 1]
        elif chave in d["papeis"]:
            pid = chave
        elif chave in rotulos:
            pid = rotulos[chave]
        else:
            sair(f"ERRO: papel desconhecido: {p!r}. Válidos: {', '.join(ordem)} (ou 1 a {len(ordem)}, ou 'todos').")
        if pid not in escolhidos:
            escolhidos.append(pid)
    return [pid for pid in ordem if pid in escolhidos]


def resolver(d, ids):
    etapas = {0}
    skills, scripts, validacao = [], [], []
    for pid in ids:
        p = d["papeis"][pid]
        etapas.update(p["etapas"])
        for lista, itens in ((skills, p["skills_extra"]), (scripts, p["scripts"]), (validacao, p["dev_validacao"])):
            lista += [i for i in itens if i not in lista]
    etapas_info = [{"numero": n, **d["etapas"][str(n)]} for n in sorted(etapas)]
    catalogos = []
    for pid in ids:
        arq = DADOS.parent / d["papeis"][pid]["verificacoes"]
        catalogos.append({"papel": pid, "arquivo": str(arq), "total": len(verificacoes(arq))})
        do_projeto = PROJETO / f"{pid}.md"
        if do_projeto.is_file():
            catalogos.append({"papel": pid, "arquivo": str(do_projeto), "total": len(verificacoes(do_projeto)),
                              "projeto": True})
    for e in etapas_info:
        if e["skill"] not in skills:
            skills.append(e["skill"])
    return {
        "papeis": ids,
        "rotulos": [d["papeis"][i]["rotulo"] for i in ids],
        "todos": len(ids) == len(d["papeis"]),
        "etapas": etapas_info,
        "areas": [e["area"] for e in etapas_info if e["area"]],
        "skills": skills,
        "scripts": scripts,
        "dev_validacao": validacao,
        "propostas_arquitetura": any(d["papeis"][i]["propostas_arquitetura"] for i in ids),
        "verificacoes": catalogos,
        "total_verificacoes": sum(c["total"] for c in catalogos),
    }


CELULA = r"\s*((?:[^|\\]|\\.)+?)\s*\|"
LINHA = re.compile(r"^\|\s*([a-z]+-\d{3})\s*\|" + CELULA + r"\s*(CRITICAL|HIGH|MEDIUM|LOW)\s*\|" + CELULA + CELULA + r"\s*$")


def verificacoes(arquivo):
    """Linhas do catálogo: [{id, tema, sev, verificacao, detectar}]."""
    itens = []
    for linha in Path(arquivo).read_text(encoding="utf-8").splitlines():
        m = LINHA.match(linha)
        if m:
            itens.append(dict(zip(("id", "tema", "sev", "verificacao", "detectar"), m.groups(), strict=True)))
    return itens


def sair(msg, codigo=2):
    print(msg)
    sys.exit(codigo)


def main():
    if len(sys.argv) < 2:
        sair(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    d = carregar()
    if cmd == "menu":
        perguntas = []
        for m in d["menu"]:
            opcoes = [{"label": d["papeis"][pid]["rotulo"], "description": d["papeis"][pid]["resumo"]} for pid in m["papeis"]]
            if m.get("opcao_todos"):
                opcoes.append({"label": m["opcao_todos"], "description": "Todas as áreas acima, como na auditoria completa."})
            perguntas.append({"question": m["pergunta"], "header": m["header"], "multiSelect": True, "options": opcoes})
        print(json.dumps({"questions": perguntas}, ensure_ascii=False, indent=2))
    elif cmd == "lista":
        print("Quais áreas o sentinela deve cobrir? Responda com os números (ex.: 3, 6) ou 'todos'.")
        for i, p in enumerate(d["papeis"].values(), 1):
            print(f"  [{i}] {p['rotulo']}: {p['resumo']}")
    elif cmd == "resolver":
        curto = "--curto" in args
        r = resolver(d, ids_da_selecao(d, [a for a in args if a != "--curto"]))
        if not curto:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        else:
            print(f"Áreas: {', '.join(r['rotulos'])} ({','.join(r['papeis'])})")
            print("Etapas: " + "; ".join(f"{e['numero']} {e['nome']} [{e['skill']}]" for e in r["etapas"]))
            extras = [s for s in r["skills"] if s not in {e["skill"] for e in r["etapas"]}]
            print(f"Skills extras: {', '.join(extras) or 'nenhuma'}")
            print(f"Scripts: {', '.join(r['scripts']) or 'nenhum'}")
            print(f"Validação no --dev: {', '.join(r['dev_validacao']) or 'nenhuma'}")
            print(f"Propostas de arquitetura: {'sim' if r['propostas_arquitetura'] else 'não'}")
            print(f"Verificações ({r['total_verificacoes']}): "
                  + "; ".join(f"{c['papel']}{' (projeto)' if c.get('projeto') else ''}: {c['arquivo']} ({c['total']})"
                              for c in r["verificacoes"]))
    elif cmd == "salvar":
        ids = ids_da_selecao(d, args)
        SALVO.parent.mkdir(exist_ok=True)
        tmp = SALVO.with_suffix(".tmp")
        tmp.write_text(json.dumps({"papeis": ids}, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, SALVO)
        print(",".join(ids))
    elif cmd == "verificacoes":
        ordem_sev = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        minima = "LOW"
        if "--sev" in args:
            i = args.index("--sev")
            minima = (args[i + 1] if i + 1 < len(args) else "").upper()
            if minima not in ordem_sev:
                sair("ERRO: --sev deve ser CRITICAL, HIGH, MEDIUM ou LOW.")
            del args[i:i + 2]
        for c in resolver(d, ids_da_selecao(d, args))["verificacoes"]:
            itens = [v for v in verificacoes(c["arquivo"]) if ordem_sev.index(v["sev"]) >= ordem_sev.index(minima)]
            print(f"## {d['papeis'][c['papel']]['rotulo']} ({len(itens)} de {c['total']}) {c['arquivo']}")
            for v in itens:
                print(f"{v['id']} [{v['sev']}] {v['verificacao']}  (detectar: {v['detectar']})")
    elif cmd == "salvo":
        try:
            ids = json.loads(SALVO.read_text(encoding="utf-8")).get("papeis") or []
        except (OSError, ValueError):
            return 0
        validos = [i for i in ids if i in d["papeis"]]
        if validos:
            print(",".join(validos))
    else:
        sair(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
