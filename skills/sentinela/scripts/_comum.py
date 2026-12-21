#!/usr/bin/env python3
"""Módulo comum dos scripts do sentinela (biblioteca padrão apenas; não é um comando).

- Chave do HMAC em ~/.sentinela/chave (fora do projeto, permissão 0600, criada no primeiro uso).
- estado.json assinado (campo "_mac") e turno-usuario assinado ("<hora> <mac>").
- Trilha .sentinela/audit.jsonl em cadeia: cada linha leva "ant", o sha256 da linha anterior.
- Arquivos de controle: só os scripts do sentinela escrevem neles (os hooks bloqueiam o resto).

Uso pela linha de comando (só para o block-db.sh, que é shell):
  _comum.py registrar <pasta .sentinela> <evento> [detalhe]
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows sem WSL: grava sem trava (escrita concorrente na trilha fica sem garantia)
    fcntl = None

CONTROLE = ("ativo", "atual", "turno-usuario", "audit.jsonl")
VALIDADE_ATIVO = 43200  # 12 h: execução abandonada não trava o projeto
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def slug_valido(slug):
    return isinstance(slug, str) and SLUG.fullmatch(slug) is not None


def msg_slug(slug):
    return (f"slug inválido: {slug!r}. Use de 1 a 64 caracteres: letras minúsculas, números e hífen, começando por "
            "letra ou número (ex.: cadastro-camera).")
ZERO = "0" * 64


# ------------------------------------------------------------------ raiz do projeto
def achar_sentinela(cwd):
    """Pasta mais próxima, de cwd para cima, que tem .sentinela/; None se nenhuma."""
    d = os.path.abspath(cwd)
    while True:
        if os.path.isdir(os.path.join(d, ".sentinela")):
            return d
        pai = os.path.dirname(d)
        if pai == d:
            return None
        d = pai


def ativo(raiz):
    """Hora de criação de <raiz>/.sentinela/ativo se tiver menos de 12 h; senão None (inativo ou vencido)."""
    try:
        with open(os.path.join(raiz, ".sentinela", "ativo"), encoding="utf-8") as f:
            criado = int(re.sub(r"\D", "", f.read()[:20]))
    except (OSError, ValueError):
        return None
    return criado if time.time() - criado < VALIDADE_ATIVO else None


def achar_raiz(cwd):
    """Raiz do projeto: a pasta com .sentinela/ mais próxima acima; senão a raiz do git; senão o próprio cwd."""
    achada = achar_sentinela(cwd)
    if achada:
        return achada
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True,
                           timeout=5, check=False)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.abspath(cwd)


# ------------------------------------------------------------------ chave e HMAC
def caminho_chave():
    return Path.home() / ".sentinela" / "chave"


def chave():
    arq = caminho_chave()
    try:
        return arq.read_bytes().strip()
    except FileNotFoundError:
        pass
    arq.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        fd = os.open(arq, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:  # outro processo criou ao mesmo tempo
        return arq.read_bytes().strip()
    with os.fdopen(fd, "w") as f:
        f.write(secrets.token_hex(32))
    return arq.read_bytes().strip()


def caminho_sem_hooks():
    """Marcador gravado por install.sh / install-kiro.sh: instalação sem os hooks do plugin."""
    return Path.home() / ".sentinela" / "sem-hooks"


def instalacao_sem_hooks():
    try:
        return bool(caminho_sem_hooks().read_text(encoding="utf-8").strip())
    except OSError:
        return False


def chave_criada_em():
    chave()
    return caminho_chave().stat().st_mtime


def mac(texto):
    return hmac.new(chave(), texto.encode("utf-8"), hashlib.sha256).hexdigest()


def canonico(dados):
    return json.dumps(dados, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def assinar_estado(e):
    corpo = {k: v for k, v in e.items() if k != "_mac"}
    return {**corpo, "_mac": mac("estado:" + canonico(corpo))}


def estado_valido(e, caminho=None):
    """Assinatura confere. Sem "_mac": só vale o estado.json anterior à criação da chave (instalação antiga),
    que é assinado na próxima gravação; um arquivo sem assinatura mais novo que a chave foi adulterado."""
    if not isinstance(e, dict):
        return False
    if "_mac" not in e:
        try:
            return caminho is not None and os.path.getmtime(caminho) < chave_criada_em()
        except OSError:
            return False
    corpo = {k: v for k, v in e.items() if k != "_mac"}
    return hmac.compare_digest(str(e["_mac"]), mac("estado:" + canonico(corpo)))


def texto_turno(raiz, quando):
    return f"{quando} {mac(f'turno:{os.path.realpath(raiz)}:{quando}')}\n"


def ler_turno(raiz):
    """(hora, valido): hora da última resposta do usuário; valido=False se o arquivo existe e foi forjado."""
    try:
        partes = (Path(raiz) / ".sentinela" / "turno-usuario").read_text(encoding="utf-8").split()
    except FileNotFoundError:
        return 0.0, True
    except OSError:
        return 0.0, False
    if len(partes) != 2:
        return 0.0, False
    quando, assinatura = partes
    if not hmac.compare_digest(assinatura, mac(f"turno:{os.path.realpath(raiz)}:{quando}")):
        return 0.0, False
    try:
        return float(quando), True
    except ValueError:
        return 0.0, False


# ------------------------------------------------------------------ trilha em cadeia
def _hash_linha(linha):
    return hashlib.sha256(linha.rstrip("\n").encode("utf-8")).hexdigest()


def _ultima_linha(f):
    f.seek(0, os.SEEK_END)
    fim = f.tell()
    if fim == 0:
        return None
    pos, bloco = fim, b""
    while pos > 0:
        passo = min(4096, pos)
        pos -= passo
        f.seek(pos)
        bloco = f.read(passo) + bloco
        if bloco.rstrip(b"\n").count(b"\n") >= 1:
            break
    linhas = [x for x in bloco.split(b"\n") if x.strip()]
    return linhas[-1].decode("utf-8", errors="replace") if linhas else None


def registrar(pasta_sentinela, evento, slug=None, etapa=None, detalhe=None, commit=None, **extra):
    """Acrescenta um evento à trilha, encadeado ao anterior. Nunca levanta exceção (hooks não travam)."""
    try:
        os.makedirs(pasta_sentinela, exist_ok=True)
        linha = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "evento": evento, "slug": slug,
                 "etapa": etapa, "detalhe": detalhe, "commit": commit, **extra}
        linha = {k: v for k, v in linha.items() if v is not None}
        with open(os.path.join(pasta_sentinela, "audit.jsonl"), "a+b") as f:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_EX)
            anterior = _ultima_linha(f)
            linha["ant"] = _hash_linha(anterior) if anterior else ZERO
            f.seek(0, os.SEEK_END)
            f.write((json.dumps(linha, ensure_ascii=False) + "\n").encode("utf-8"))
            f.flush()
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_UN)
        return True
    except OSError:
        return False


def verificar_trilha(caminho):
    """(linhas, legado, problema): problema é None se íntegra; senão (número da linha, motivo).
    Linhas antigas sem "ant" no começo do arquivo são legado (anteriores à cadeia) e não são conferidas."""
    try:
        linhas = Path(caminho).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return 0, 0, None
    anterior, na_cadeia, legado = None, False, 0
    for n, linha in enumerate(linhas, 1):
        if not linha.strip():
            continue
        try:
            ev = json.loads(linha)
        except ValueError:
            return len(linhas), legado, (n, "não é JSON válido")
        if "ant" not in ev:
            if na_cadeia:
                return len(linhas), legado, (n, "linha sem o hash da anterior no meio da cadeia")
            legado += 1
            anterior = linha
            continue
        esperado = _hash_linha(anterior) if anterior is not None else ZERO
        if ev["ant"] != esperado:
            alvo = n - 1 if anterior is not None and na_cadeia else n
            return len(linhas), legado, (alvo, f"a linha {n} não confere com a anterior (alterada ou removida)")
        na_cadeia, anterior = True, linha
    return len(linhas), legado, None


# ------------------------------------------------------------------ arquivos de controle
def e_controle(caminho, raiz, remocao=False):
    """O caminho (absoluto) é um arquivo de controle de <raiz>/.sentinela. Com remocao=True, também a pasta que
    contém algum (rm -rf .sentinela, rm -rf <projeto>, mv .sentinela/<slug>)."""
    pasta = os.path.realpath(os.path.join(raiz, ".sentinela"))
    alvo = os.path.realpath(caminho)
    if alvo == pasta:
        return True
    if remocao and pasta.startswith(alvo.rstrip(os.sep) + os.sep):
        return True
    if not alvo.startswith(pasta + os.sep):
        return False
    rel = os.path.relpath(alvo, pasta).split(os.sep)
    if len(rel) == 1:
        return rel[0] in CONTROLE or (remocao and os.path.isfile(os.path.join(alvo, "estado.json")))
    return len(rel) == 2 and rel[1] in ("estado.json", "estado.json.tmp")


def menciona_chave(arg, cwd=None):
    """O argumento é o caminho da chave do HMAC ou do marcador sem-hooks (~, $HOME e relativo resolvidos)."""
    arg = str(arg).strip()
    for var in ("${HOME}", "$HOME"):
        if arg.startswith(var):
            arg = str(Path.home()) + arg[len(var):]
    for prefixo in ("--file=", "of=", "if="):
        if arg.startswith(prefixo):
            arg = arg[len(prefixo):]
    if not arg or "\n" in arg:
        return False
    caminho = os.path.expanduser(arg)
    if not os.path.isabs(caminho):
        caminho = os.path.join(cwd or os.getcwd(), caminho)
    return os.path.realpath(caminho) in (os.path.realpath(caminho_chave()), os.path.realpath(caminho_sem_hooks()))


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "registrar":
        registrar(sys.argv[2], sys.argv[3], detalhe=" ".join(sys.argv[4:]) or None)
        sys.exit(0)
    print(__doc__)
    sys.exit(2)
