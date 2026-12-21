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

Arquivos de controle (sempre, com ou sem pipeline, enquanto existir .sentinela/): estado.json, atual,
turno-usuario, ativo e audit.jsonl não aceitam escrita, remoção nem movimentação pelas ferramentas
nem pelo shell; só os scripts do sentinela (Python) mexem neles. Comando que cita a chave do HMAC
(~/.sentinela/chave) também é bloqueado. estado.json com assinatura que não confere: trata como
adulterado e bloqueia a escrita no projeto.
Saída 2 = bloqueia e devolve o motivo (stderr) ao agente. Qualquer erro de leitura: saída 0.
Limite conhecido: escrita por código inline (python -c, node -e) não é detectada; a regra continua valendo.
"""
import json
import os
import re
import shlex
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _comum as comum  # noqa: E402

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


def achar_projeto(cwd):
    """Pasta mais próxima, acima de cwd, que tem .sentinela/ (com ou sem feature em andamento)."""
    d = os.path.abspath(cwd)
    while True:
        if os.path.isdir(os.path.join(d, ".sentinela")):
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
    return [a for a, remocao in alvos_tipados(cmd) if not remocao]


def alvos_tipados(cmd):
    """[(caminho, remocao)]: remocao=True quando o comando apaga ou move o caminho (rm, unlink, origem do mv)."""
    try:
        segs = list(segmentos(cmd))
    except ValueError:
        return []
    alvos, remocoes = [], []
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
        if prog in ("rm", "unlink", "rmdir", "shred"):
            remocoes += livres
        elif prog in ("tee", "touch", "truncate"):
            alvos += livres
        elif prog in ("cp", "mv", "install", "ln", "rsync") and len(livres) >= 2:
            if prog == "mv":
                remocoes += livres[:-1] if "-t" not in args else livres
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
    return [(a, False) for a in alvos if a] + [(a, True) for a in remocoes if a]


def bloqueado(alvo, cwd, raiz):
    abs_ = os.path.normpath(alvo if os.path.isabs(alvo) else os.path.join(cwd, os.path.expanduser(alvo)))
    dentro = abs_ == raiz or abs_.startswith(raiz + os.sep)
    em_sentinela = abs_.startswith(os.path.join(raiz, ".sentinela") + os.sep) or abs_ == os.path.join(raiz, ".sentinela")
    return dentro and not em_sentinela


def registrar(raiz, evento, slug, etapa, detalhe):
    comum.registrar(os.path.join(raiz, ".sentinela"), evento, slug=slug, etapa=etapa, detalhe=detalhe)


def controle(ti, cwd):
    """Mensagem de bloqueio se a ferramenta mexe num arquivo de controle ou cita a chave; senão None."""
    if isinstance(ti, dict):
        cmd = ti.get("command") or ti.get("cmd")
        caminho = ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or ""
    else:
        cmd, caminho = ti if isinstance(ti, str) else None, ""
    try:  # só argumentos do comando (corpo de heredoc e texto de documentação não contam)
        palavras = [p for seg in segmentos(cmd) for p in seg] if cmd else [caminho]
    except ValueError:
        palavras = [cmd]
    if any(comum.menciona_chave(p, cwd) for p in palavras):
        return None, ("a chave do HMAC e o marcador de instalação do sentinela (~/.sentinela/) não podem ser lidos "
                      "nem alterados pelo agente")
    projeto = achar_projeto(cwd)
    if not projeto:
        return None, None
    alvos = alvos_tipados(cmd) if cmd else [(caminho, False)] if caminho else []

    def abs_(a):
        return os.path.normpath(a if os.path.isabs(a) else os.path.join(cwd, os.path.expanduser(a)))

    tocados = [a for a, remocao in alvos if comum.e_controle(abs_(a), projeto, remocao)]
    if tocados:
        return projeto, (f"{', '.join(tocados)} é arquivo de controle do sentinela (estado.json, atual, turno-usuario, "
                         "ativo, audit.jsonl): só os scripts do sentinela escrevem nele. Use estado.py "
                         "(ativar, encerrar, gate, aprovar, avancar) em vez de editar, apagar ou mover o arquivo.")
    return projeto, None


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    ti = d.get("tool_input")
    cwd = d.get("cwd") or os.getcwd()
    projeto, motivo = controle(ti, cwd)
    if motivo:
        if projeto:
            registrar(projeto, "controle_bloqueado", None, None, motivo.split(" é arquivo")[0])
        print(f"BLOQUEADO pelo sentinela: {motivo}", file=sys.stderr)
        return 2
    raiz = achar_raiz(cwd)
    if not raiz or not ativo(raiz):
        return 0
    try:
        with open(os.path.join(raiz, ".sentinela", "atual"), encoding="utf-8") as f:
            slug = f.read().strip()
        arq_estado = os.path.join(raiz, ".sentinela", slug, "estado.json")
        with open(arq_estado, encoding="utf-8") as f:
            estado = json.load(f)
    except Exception:  # noqa: BLE001 - hook nunca trava o trabalho por falha própria de leitura
        return 0
    if not comum.estado_valido(estado, arq_estado):
        estado = {"atual": 1, "status": "em_andamento"}  # adulterado: trava como na etapa 1
        registrar(raiz, "estado_adulterado", slug, None, f"{arq_estado}: assinatura não confere")
    etapa = estado.get("atual", 0)
    if estado.get("status") != "em_andamento":
        return 0
    rev = (estado.get("etapas", {}).get(str(etapa)) or {}).get("revisao") or {}
    congelados = [os.path.normpath(os.path.join(raiz, a)) for a in rev.get("arquivos", {})] \
        if rev.get("veredito") in ("pronto", "pendencias") else []
    if etapa >= 4 and not congelados:
        return 0

    if isinstance(ti, str):
        alvos = alvos_bash(ti)
    elif isinstance(ti, dict) and (ti.get("command") or ti.get("cmd")):
        alvos = alvos_bash(ti.get("command") or ti.get("cmd"))
    elif isinstance(ti, dict):
        alvos = [ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or ""]
    else:
        return 0
    def abs_(a):
        return os.path.normpath(a if os.path.isabs(a) else os.path.join(cwd, os.path.expanduser(a)))

    tocados = [a for a in alvos if a and any(abs_(a) == c or c.startswith(abs_(a) + os.sep) for c in congelados)]
    if tocados:
        registrar(raiz, "escrita_congelada", slug, etapa, ", ".join(tocados))
        print(f"BLOQUEADO pelo sentinela: {', '.join(tocados)} foi revisado e está congelado até a etapa {etapa} avançar.\n"
              "Não aplique sugestões depois da revisão: mostre-as ao usuário no pedido de aprovação. Se o usuário pedir "
              f"mudanças, rode 'estado.py descongelar {slug} \"<pedido>\"', ajuste, rode o gate e revise de novo.",
              file=sys.stderr)
        return 2
    if etapa >= 4:
        return 0
    proibidos = [a for a in alvos if a and bloqueado(a, cwd, raiz)]
    if not proibidos:
        return 0

    registrar(raiz, "escrita_bloqueada", slug, etapa, ", ".join(proibidos))
    print(f"BLOQUEADO pelo sentinela: a feature '{slug}' está na etapa {etapa}; código do projeto só a partir da etapa 4.\n"
          f"Alvo: {', '.join(proibidos)}\n"
          f"Nas etapas 1 a 3, escreva só em .sentinela/{slug}/ (estado.md, spec.md, openapi.yaml).\n"
          f"Conclua o gate e a aprovação do usuário com estado.py e rode 'estado.py avancar {slug}'. "
          "Não contorne (outro comando, script inline, edição de estado.json).", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
