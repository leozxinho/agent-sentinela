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
Também entra em bash/sh/zsh -c, eval, xargs, find -exec/-execdir/-delete e heredoc para shell; entende as
opções globais do git (-C, -c, --git-dir) e os subcomandos que escrevem (checkout, reset, clean, switch, mv,
rm, restore, worktree, rebase...); rm, rmdir, unlink, mkdir, chmod, chown, curl -o/-O, wget, tar -x (-C),
unzip (-d), rsync e ln (origem dentro do projeto vira atalho de escrita). Caminhos com symlink são resolvidos
(realpath); $PWD, $(pwd) e $HOME são expandidos; alvo com outra variável, com a escrita travada, bloqueia.
Comando que não dá para analisar (aspas sem fechar), com a escrita travada: bloqueia.

Limite conhecido: código inline (python -c, node -e, heredoc para o interpretador) é lido por heurística:
open(..., "w"/"a"), writeFile*, appendFile*, Path(...).write_text/write_bytes, os.remove, shutil.rmtree;
escrita sem caminho literal conta como o diretório atual. Script em arquivo (python3 gera.py) e escrita
montada em tempo de execução não são detectados: o hook lê o texto do comando, não impede evasão deliberada.
A regra continua valendo.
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
PREFIXOS = {"sudo", "doas", "env", "exec", "time", "nice", "ionice", "nohup", "command", "builtin", "timeout", "stdbuf"}
OPCOES_COM_VALOR = {"sudo": {"-u", "-g", "-C", "-p", "-r", "-t", "-U", "-h", "-D"}, "env": {"-u", "-C", "-S"},
                    "nice": {"-n"}, "ionice": {"-c", "-n"}, "timeout": {"-s", "-k", "--signal", "--kill-after"},
                    "stdbuf": {"-i", "-o", "-e"}, "doas": {"-u"}}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
INTERPRETADOR = re.compile(r"(python[0-9.]*|pypy[0-9.]*|node|nodejs|bun|deno|ruby|perl|php)")
GIT_ESCRITA = {"apply", "checkout", "restore", "stash", "am", "cherry-pick", "revert", "merge", "pull",
               "reset", "clean", "switch", "mv", "rm", "worktree", "rebase"}
GIT_OPCOES_COM_VALOR = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
XARGS_COM_VALOR = {"-n", "-L", "-P", "-d", "-E", "-s", "-a", "--max-args", "--max-lines", "--max-procs",
                   "--delimiter", "--arg-file"}
_LIT = r"""(['"`])(?P<p>[^'"`]+)\1"""
INLINE = [  # escrita com caminho literal em código inline
    re.compile(r"\bopen\(\s*" + _LIT + r"""\s*,\s*(?:mode\s*=\s*)?['"][^'"]*[wax+]"""),
    re.compile(r"\b(?:writeFileSync|writeFile|appendFileSync|appendFile|createWriteStream|rmSync|unlinkSync|"
               r"mkdirSync|renameSync|truncateSync|rmdirSync)\(\s*" + _LIT),
    re.compile(r"\bPath\(\s*" + _LIT + r"\s*\)\s*\.\s*(?:write_text|write_bytes|touch|unlink|mkdir|rmdir|rename|"
               r"replace|open\(\s*['\"][^'\"]*[wax+])"),
    re.compile(r"\bos\.(?:remove|unlink|rmdir|removedirs|makedirs|mkdir|rename|replace|truncate)\(\s*" + _LIT),
    re.compile(r"\bshutil\.(?:rmtree|move)\(\s*" + _LIT),
    re.compile(r"\bshutil\.copy\w*\(\s*[^,]+,\s*" + _LIT),
    re.compile(r"\bFile\.(?:write|open)\(\s*" + _LIT),
]
INTENCAO_INLINE = re.compile(r"""\bopen\([^)]*,\s*['"][^'"]*[wax+]|writeFileSync|writeFile\(|appendFile|"""
                             r"write_text|write_bytes|\bos\.(?:remove|unlink)\(|shutil\.rmtree|File\.write")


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


class ComandoIlegivel(Exception):
    """O comando não pôde ser analisado (aspas sem fechar, por exemplo)."""


def opcoes_fora(args):
    return [a for a in args if not a.startswith("-")]


def _heredoc_inicio(linha):
    return re.search(r"(?<!<)<<-?(?!<)\s*['\"]?(\w+)['\"]?", linha)


def normalizar(cmd):
    """Tira corpos de heredoc, junta continuações de linha e troca quebras de linha por ';'."""
    out, fim = [], None
    for linha in cmd.replace("\\\n", " ").split("\n"):
        if fim is not None:
            if linha.strip() == fim:
                fim = None
            continue
        out.append(linha)
        m = _heredoc_inicio(linha)
        if m:
            fim = m.group(1)
    return " ; ".join(out)


def heredocs(cmd):
    """[(programa que recebe o heredoc, corpo)]."""
    achados, fim, prog, corpo = [], None, None, []
    for linha in cmd.replace("\\\n", " ").split("\n"):
        if fim is not None:
            if linha.strip() == fim:
                achados.append((prog, "\n".join(corpo)))
                fim, corpo = None, []
            else:
                corpo.append(linha)
            continue
        m = _heredoc_inicio(linha)
        if m:
            fim = m.group(1)
            antes = re.split(r"[;&|]", linha[:m.start()])[-1]
            try:
                palavras = tirar_prefixos(shlex.split(antes))
            except ValueError:
                palavras = []
            prog = os.path.basename(palavras[0]) if palavras else ""
    return achados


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


def tirar_prefixos(palavras):
    palavras = list(palavras)
    while palavras and (palavras[0] in PREFIXOS or re.fullmatch(r"[A-Za-z_]\w*=.*", palavras[0])):
        prefixo = palavras.pop(0)
        while palavras and palavras[0].startswith("-"):  # opções do prefixo (sudo -u x)
            op = palavras.pop(0)
            if op in OPCOES_COM_VALOR.get(prefixo, ()) and palavras:
                palavras.pop(0)
        if prefixo == "timeout" and palavras:  # duração
            palavras.pop(0)
    return palavras


def alvos_bash(cmd):
    """Caminhos que o comando escreve. Comando que não dá para analisar: lista vazia."""
    try:
        return [a for a, remocao in alvos_tipados(cmd) if not remocao]
    except ComandoIlegivel:
        return []


def alvos_inline(codigo):
    """Caminhos escritos por código inline (python -c, node -e, heredoc para o interpretador): heurística."""
    achados = [m.group("p") for padrao in INLINE for m in padrao.finditer(codigo)]
    if not achados and INTENCAO_INLINE.search(codigo):
        achados = ["."]  # escreve, mas o caminho não é literal: trata como o diretório atual
    return achados


def valor_opcao(args, curtas, longas):
    """Valores de uma opção: -o X, -oX, -so X (curta no fim do grupo), --output X, --output=X."""
    valores = []
    for i, a in enumerate(args):
        prox = args[i + 1] if i + 1 < len(args) else None
        if a in longas and prox is not None:
            valores.append(prox)
        elif any(a.startswith(lo + "=") for lo in longas):
            valores.append(a.split("=", 1)[1])
        elif re.fullmatch(r"-[A-Za-z]+", a) and not a.startswith("--"):
            for k, c in enumerate(a[1:], 1):
                if c in curtas:
                    resto = a[k + 1:]
                    if resto:
                        valores.append(resto)
                    elif prox is not None:
                        valores.append(prox)
                    break
    return valores


def tem_flag(args, curtas, longas=()):
    return any(a in longas or (re.fullmatch(r"-[A-Za-z]+", a) and any(c in a[1:] for c in curtas)) for a in args)


def alvos_programa(prog, args, prof):
    """(escritos, removidos) por um programa com seus argumentos."""
    livres = opcoes_fora(args)
    escritos, removidos = [], []
    if prog in SHELLS:
        for i, a in enumerate(args):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", a) and i + 1 < len(args):
                return _separar(alvos_tipados(args[i + 1], prof + 1))
    elif prog == "eval":
        return _separar(alvos_tipados(" ".join(args), prof + 1))
    elif prog == "xargs":
        i, repl = 0, None
        while i < len(args) and args[i].startswith("-"):
            a = args[i]
            if a in ("-I", "-i") and i + 1 < len(args) and a == "-I":
                repl, i = args[i + 1], i + 2
                continue
            if a.startswith("-I") and len(a) > 2:
                repl = a[2:]
            elif a in XARGS_COM_VALOR:
                i += 1
            i += 1
        interno = args[i:]
        if interno:
            interno = [x.replace(repl, ".") for x in interno] if repl else interno + ["."]
            return _separar(alvos_tipados(shlex.join(interno), prof + 1))
    elif prog == "find":
        raizes = []
        for a in args:
            if a.startswith("-") or a in ("(", "!", ")"):
                break
            raizes.append(a)
        raizes = raizes or ["."]
        if "-delete" in args:
            removidos += raizes
        for i, a in enumerate(args):
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                interno = []
                for x in args[i + 1:]:
                    if x in (";", "+"):
                        break
                    interno.append(x)
                for r in raizes:
                    e, rm = _separar(alvos_tipados(shlex.join(x.replace("{}", r) for x in interno), prof + 1))
                    escritos += e
                    removidos += rm
            elif a in ("-fprint", "-fprint0", "-fprintf", "-fls") and i + 1 < len(args):
                escritos.append(args[i + 1])
    elif prog == "git":
        base, i = None, 0
        while i < len(args) and args[i].startswith("-"):
            a = args[i]
            if a in GIT_OPCOES_COM_VALOR and i + 1 < len(args):
                if a == "-C":
                    base = os.path.join(base, args[i + 1]) if base else args[i + 1]
                i += 2
                continue
            i += 1
        if i < len(args) and args[i] in GIT_ESCRITA:
            escritos.append(base or ".")
    elif prog in ("rm", "unlink", "rmdir", "shred"):
        removidos += livres
    elif prog in ("tee", "touch", "truncate"):
        escritos += livres
    elif prog == "mkdir":
        escritos += [a for a in livres if a not in valor_opcao(args, "m", ("--mode",))]
    elif prog in ("chmod", "chown", "chgrp"):
        escritos += livres if any(a.startswith("--reference") for a in args) else livres[1:]
    elif prog == "curl":
        escritos += [v for v in valor_opcao(args, "o", ("--output",)) if v != "-"]
        escritos += valor_opcao(args, "", ("--output-dir",))
        if tem_flag(args, "O", ("--remote-name", "--remote-name-all")):
            escritos.append(".")
    elif prog == "wget":
        saida = [v for v in valor_opcao(args, "O", ("--output-document",)) if v != "-"]
        pasta = valor_opcao(args, "P", ("--directory-prefix",))
        escritos += saida + pasta
        if not saida and not pasta and not valor_opcao(args, "O", ("--output-document",)) and livres:
            escritos.append(".")
    elif prog in ("tar", "bsdtar", "gtar"):
        antigo = bool(args) and not args[0].startswith("-") and "x" in args[0]
        if antigo or tem_flag(args, "x", ("--extract", "--get")):
            escritos += valor_opcao(args, "C", ("--directory",)) or ["."]
    elif prog == "unzip":
        if not tem_flag(args, "lvtZ"):
            escritos += valor_opcao(args, "d", ("--directory",)) or ["."]
    elif prog in ("cp", "mv", "install", "ln", "rsync") and len(livres) >= 2:
        if prog == "mv":
            removidos += livres[:-1] if "-t" not in args else livres
        if prog == "ln":
            escritos += livres  # origem dentro do projeto também: o link vira um atalho para escrever nele
        elif "-t" in args:
            escritos.append(args[args.index("-t") + 1] if args.index("-t") + 1 < len(args) else "")
        else:
            escritos.append(livres[-1])
    elif prog in ("sed", "gsed") and any(a == "-i" or a.startswith("-i") or a == "--in-place" for a in args):
        escritos += livres[1:] if livres else []
    elif prog == "perl" and any(re.fullmatch(r"-\w*i\w*", a) for a in args):
        escritos += livres
    elif prog == "dd":
        escritos += [a[3:] for a in args if a.startswith("of=")]
    elif prog == "patch":
        escritos.append(".")
    if INTERPRETADOR.fullmatch(prog):
        escritos += alvos_inline(" ".join(args))
    return escritos, removidos


def _separar(tipados):
    return [a for a, r in tipados if not r], [a for a, r in tipados if r]


def alvos_tipados(cmd, prof=0):
    """[(caminho, remocao)]: remocao=True quando o comando apaga ou move o caminho (rm, unlink, origem do mv).
    Entra em bash -c, sh -c, eval, xargs, find -exec e heredoc para shell ou interpretador.
    Comando que não dá para analisar: ComandoIlegivel."""
    if prof > 5:
        raise ComandoIlegivel("aninhamento demais")
    try:
        segs = list(segmentos(cmd))
    except ValueError as ex:
        raise ComandoIlegivel(str(ex)) from None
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
        palavras = tirar_prefixos(palavras)
        if not palavras:
            continue
        escritos, removidos = alvos_programa(os.path.basename(palavras[0]), palavras[1:], prof)
        alvos += escritos
        remocoes += removidos
    for prog, corpo in heredocs(cmd):
        if prog in SHELLS:
            e, r = _separar(alvos_tipados(corpo, prof + 1))
            alvos += e
            remocoes += r
        elif INTERPRETADOR.fullmatch(prog or ""):
            alvos += alvos_inline(corpo)
    return [(a, False) for a in alvos if a] + [(a, True) for a in remocoes if a]


def caminho_abs(alvo, cwd):
    """Caminho absoluto do alvo, com $PWD, $(pwd), $HOME e ~ resolvidos; None se depende de outra variável."""
    for var in ("${PWD}", "$PWD", "$(pwd)", "`pwd`"):
        if alvo.startswith(var):
            alvo = cwd + alvo[len(var):]
    for var in ("${HOME}", "$HOME"):
        if alvo.startswith(var):
            alvo = os.path.expanduser("~") + alvo[len(var):]
    if "$" in alvo or "`" in alvo:
        return None
    alvo = os.path.expanduser(alvo)
    return os.path.normpath(alvo if os.path.isabs(alvo) else os.path.join(cwd, alvo))


def bloqueado(alvo, cwd, raiz):
    """Alvo dentro do projeto e fora de .sentinela/ (symlinks resolvidos). Alvo com variável desconhecida: bloqueia."""
    abs_ = caminho_abs(alvo, cwd)
    if abs_ is None:
        return True
    real, raiz = os.path.realpath(abs_), os.path.realpath(raiz)
    dentro = real == raiz or real.startswith(raiz + os.sep)
    pasta = os.path.join(raiz, ".sentinela")
    return dentro and not (real == pasta or real.startswith(pasta + os.sep))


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
    try:
        alvos = alvos_tipados(cmd) if cmd else [(caminho, False)] if caminho else []
    except ComandoIlegivel:
        alvos = []  # sem pipeline travado, comando ilegível não bloqueia; o main decide quando há trava

    tocados = [a for a, remocao in alvos if caminho_abs(a, cwd) and comum.e_controle(caminho_abs(a, cwd), projeto,
                                                                                       remocao)]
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
        if not comum.slug_valido(slug):
            print(f"BLOQUEADO pelo sentinela: .sentinela/atual com {comum.msg_slug(slug)} Peça ao usuário para "
                  "corrigir o arquivo.", file=sys.stderr)
            return 2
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
    congelados = [os.path.realpath(os.path.join(raiz, a)) for a in rev.get("arquivos", {})] \
        if rev.get("veredito") in ("pronto", "pendencias") else []
    if etapa >= 4 and not congelados:
        return 0

    cmd = ti if isinstance(ti, str) else (ti.get("command") or ti.get("cmd")) if isinstance(ti, dict) else None
    if cmd:
        try:
            alvos = [a for a, _ in alvos_tipados(cmd)]
        except ComandoIlegivel as ex:
            registrar(raiz, "escrita_bloqueada", slug, etapa, f"comando ilegível: {ex}")
            print(f"BLOQUEADO pelo sentinela: não consegui analisar o comando ({ex}) e a feature '{slug}' está com "
                  "a escrita travada. Reescreva o comando de forma simples (aspas fechadas, sem aninhamento).",
                  file=sys.stderr)
            return 2
    elif isinstance(ti, dict):
        alvos = [ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or ""]
    else:
        return 0

    def real(a):
        c = caminho_abs(a, cwd)
        return os.path.realpath(c) if c else None

    tocados = [a for a in alvos if a and real(a)
               and any(real(a) == c or c.startswith(real(a) + os.sep) for c in congelados)]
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
