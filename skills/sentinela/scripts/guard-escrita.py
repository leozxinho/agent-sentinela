#!/usr/bin/env python3
"""Hook PreToolUse do sentinela: no pipeline --dev, nas etapas 1 a 3 (diagnóstico, spec, contrato),
só deixa escrever em .sentinela/. Código do projeto só a partir da etapa 4, depois dos gates e
aprovações registrados por estado.py.

Ferramentas cobertas: Write/Edit/MultiEdit/NotebookEdit (Claude Code), fs_write (Kiro) e Bash /
execute_bash: redirecionamento (> >>), tee, touch, cp/mv/install/ln (destino), sed -i, perl -i,
dd of=, patch, git apply/checkout/restore/stash.
Só bloqueia alvo DENTRO do projeto e fora de .sentinela/ (arquivo temporário fora do projeto pode).

Ativo quando: existe .sentinela/atual (feature em andamento), o estado dela está "em_andamento"
e .sentinela/ativo tem menos de 12 h (pipeline abandonado não trava o projeto).
Saída 2 = bloqueia e devolve o motivo (stderr) ao agente. Qualquer erro de leitura: saída 0.
Limite conhecido: escrita por código inline (python -c, node -e) não é detectada; a regra continua valendo.
"""
import json
import os
import re
import shlex
import sys
import time
from datetime import datetime

SEPARADORES = {";", "&&", "||", "|", "&", "\n", "(", ")", "|&", ";;"}
PREFIXOS = {"sudo", "env", "exec", "time", "nice", "nohup", "command", "builtin"}
OPCOES_COM_VALOR = {"sudo": {"-u", "-g", "-C", "-p", "-r", "-t", "-U", "-h", "-D"}, "env": {"-u", "-C", "-S"}, "nice": {"-n"}}
GIT_ESCRITA = {"apply", "checkout", "restore", "stash", "am", "cherry-pick", "revert", "merge", "pull"}


def achar_raiz(cwd):
    d = os.path.abspath(cwd)
    while True:
        if os.path.isfile(os.path.join(d, ".sentinela", "atual")):
            return d
        pai = os.path.dirname(d)
        if pai == d:
            return None
        d = pai


def ativo(raiz):
    try:
        criado = int(re.sub(r"\D", "", open(os.path.join(raiz, ".sentinela", "ativo")).read()[:20]))
    except (OSError, ValueError):
        return False
    return time.time() - criado < 43200


def opcoes_fora(args):
    return [a for a in args if not a.startswith("-")]


def normalizar(cmd):
    """Tira corpos de heredoc, junta continuações de linha e troca quebras de linha por ';'."""
    out, fim = [], None
    for linha in cmd.replace("\\\n", " ").split("\n"):
        if fim is not None:
            if linha.strip() == fim:
                fim = None
            continue
        out.append(linha)
        m = re.search(r"(?<!<)<<-?(?!<)\s*['\"]?(\w+)['\"]?", linha)
        if m:
            fim = m.group(1)
    return " ; ".join(out)


def segmentos(cmd):
    lex = shlex.shlex(normalizar(cmd), posix=True, punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    lex.commenters = ""
    atual = []
    for tok in lex:
        if tok in SEPARADORES:
            if atual:
                yield atual
            atual = []
        else:
            atual.append(tok)
    if atual:
        yield atual


def alvos_bash(cmd):
    """Caminhos que o comando escreve. Comando que não dá para analisar: lista vazia."""
    try:
        segs = list(segmentos(cmd))
    except ValueError:
        return []
    alvos = []
    for seg in segs:
        palavras = []
        i = 0
        while i < len(seg):
            t = seg[i]
            if t in (">", ">>", ">|", "&>", "&>>") or re.fullmatch(r"\d?>>?", t):
                if i + 1 < len(seg) and not seg[i + 1].startswith("&"):
                    alvos.append(seg[i + 1])
                i += 2
                continue
            if t in ("<", "<<", "<<<", ">&") or re.fullmatch(r"\d?[<>]&", t):
                i += 2
                continue
            palavras.append(t)
            i += 1
        while palavras and (palavras[0] in PREFIXOS or re.fullmatch(r"[A-Za-z_]\w*=.*", palavras[0])):
            prefixo = palavras.pop(0)
            while palavras and palavras[0].startswith("-"):  # opções do prefixo (sudo -u x)
                op = palavras.pop(0)
                if op in OPCOES_COM_VALOR.get(prefixo, ()) and palavras:
                    palavras.pop(0)
        if not palavras:
            continue
        prog, args = os.path.basename(palavras[0]), palavras[1:]
        livres = opcoes_fora(args)
        if prog in ("tee", "touch", "truncate"):
            alvos += livres
        elif prog in ("cp", "mv", "install", "ln", "rsync") and len(livres) >= 2:
            if "-t" in args:
                alvos.append(args[args.index("-t") + 1] if args.index("-t") + 1 < len(args) else "")
            else:
                alvos.append(livres[-1])
        elif prog in ("sed", "gsed") and any(a == "-i" or a.startswith("-i") or a == "--in-place" for a in args):
            alvos += livres[1:] if livres else []
        elif prog == "perl" and any(re.fullmatch(r"-\w*i\w*", a) for a in args):
            alvos += livres
        elif prog == "dd":
            alvos += [a[3:] for a in args if a.startswith("of=")]
        elif prog == "patch":
            alvos.append(".")
        elif prog == "git" and livres and livres[0] in GIT_ESCRITA:
            alvos.append(".")
    return [a for a in alvos if a]


def bloqueado(alvo, cwd, raiz):
    abs_ = os.path.normpath(alvo if os.path.isabs(alvo) else os.path.join(cwd, os.path.expanduser(alvo)))
    dentro = abs_ == raiz or abs_.startswith(raiz + os.sep)
    em_sentinela = abs_.startswith(os.path.join(raiz, ".sentinela") + os.sep) or abs_ == os.path.join(raiz, ".sentinela")
    return dentro and not em_sentinela


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    ti = d.get("tool_input")
    cwd = d.get("cwd") or os.getcwd()
    raiz = achar_raiz(cwd)
    if not raiz or not ativo(raiz):
        return 0
    try:
        slug = open(os.path.join(raiz, ".sentinela", "atual"), encoding="utf-8").read().strip()
        estado = json.load(open(os.path.join(raiz, ".sentinela", slug, "estado.json"), encoding="utf-8"))
    except Exception:
        return 0
    etapa = estado.get("atual", 0)
    if estado.get("status") != "em_andamento" or etapa >= 4:
        return 0

    if isinstance(ti, str):
        alvos = alvos_bash(ti)
    elif isinstance(ti, dict) and (ti.get("command") or ti.get("cmd")):
        alvos = alvos_bash(ti.get("command") or ti.get("cmd"))
    elif isinstance(ti, dict):
        alvos = [ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or ""]
    else:
        return 0
    proibidos = [a for a in alvos if a and bloqueado(a, cwd, raiz)]
    if not proibidos:
        return 0

    try:
        with open(os.path.join(raiz, ".sentinela", "audit.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                                "evento": "escrita_bloqueada", "slug": slug, "etapa": etapa,
                                "detalhe": ", ".join(proibidos)}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    print(f"BLOQUEADO pelo sentinela: a feature '{slug}' está na etapa {etapa}; código do projeto só a partir da etapa 4.\n"
          f"Alvo: {', '.join(proibidos)}\n"
          f"Nas etapas 1 a 3, escreva só em .sentinela/{slug}/ (estado.md, spec.md, openapi.yaml).\n"
          f"Conclua o gate e a aprovação do usuário com estado.py e rode 'estado.py avancar {slug}'. "
          "Não contorne (outro comando, script inline, edição de estado.json).", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
