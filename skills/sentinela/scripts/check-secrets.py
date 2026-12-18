#!/usr/bin/env python3
"""Segredos versionados no repositório (arquivos rastreados pelo git).

Uso (na raiz do repositório): check-secrets.py [caminho ...] [--json]
  sem caminho: todos os arquivos rastreados (`git ls-files`); fora de um repositório git, a pasta atual.

FALHA: chave privada, tokens com formato conhecido (AWS, GitHub, GitLab, Slack, Stripe live, Google API,
Anthropic, OpenAI, SendGrid, npm, PyPI), URL com usuário e senha, arquivo .env (ou .env.<ambiente>) versionado.
AVISO: atribuição genérica com cara de segredo (password/secret/token/api_key = "valor longo").
Os valores aparecem mascarados. Linha com `sentinela: ignore-secret` é ignorada (use para exemplos falsos).
Exemplos óbvios (.env.example, valores como changeme, xxx, <...>, ${VAR}) não contam.
Se o gitleaks estiver instalado, rode-o também: ele cobre o histórico do git, este script só o estado atual.
Saída: 0 nada encontrado | 1 segredo encontrado | 2 erro.
"""
import json
import os
import re
import subprocess
import sys

PADROES = [
    ("chave privada", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe live key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("OpenAI API key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}\b")),
    ("SendGrid key", re.compile(r"\bSG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}\b")),
    ("npm token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("PyPI token", re.compile(r"\bpypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,}\b")),
    ("URL com senha", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@'\"]+:[^\s@/'\"$<{]{4,}@[^\s/'\"]+")),
]
GENERICO = re.compile(r"""(?i)\b[\w.-]*(password|passwd|secret|token|api[_-]?key|private[_-]?key)[\w.-]*["']?"""
                      r"""\s*[:=]\s*["']([^"'\s]{8,})["']""")
FALSOS = re.compile(r"(?i)^(changeme|change_me|your[_-]|example|exemplo|dummy|fake|test|xxx+|\*+|<.*>|"
                    r"\$\{.*\}|%\(.*\)s|none|null)")
ENV_VERSIONADO = re.compile(r"(^|/)\.env(\.[\w-]+)?$")
ENV_EXEMPLO = re.compile(r"\.(example|sample|template|dist)$")
IGNORAR_DIR = {"node_modules", ".git", "dist", "build", ".venv", "venv", "vendor", ".sentinela"}


def mascarar(v):
    return v[:4] + "…" + f"({len(v)} caracteres)" if len(v) > 8 else "…"


def listar(caminhos):
    if caminhos:
        for c in caminhos:
            if os.path.isdir(c):
                for d, subs, nomes in os.walk(c):
                    subs[:] = [s for s in subs if s not in IGNORAR_DIR]
                    yield from (os.path.join(d, n) for n in nomes)
            else:
                yield c
        return
    r = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, timeout=60, check=False)
    if r.returncode == 0:
        yield from (f for f in r.stdout.split("\0") if f)
    else:
        yield from listar(["."])


def analisar(caminho):
    achados = []
    if ENV_VERSIONADO.search(caminho) and not ENV_EXEMPLO.search(caminho):
        achados.append(("FALHA", caminho, 0, "arquivo .env versionado", ""))
    try:
        if os.path.getsize(caminho) > 1_000_000:
            return achados
        with open(caminho, "rb") as f:
            dados = f.read()
    except OSError:
        return achados
    if b"\0" in dados[:4096]:
        return achados
    for i, linha in enumerate(dados.decode("utf-8", errors="replace").splitlines(), 1):
        if "sentinela: ignore-secret" in linha:
            continue
        for nome, padrao in PADROES:
            for m in padrao.finditer(linha):
                achados.append(("FALHA", caminho, i, nome, mascarar(m.group(0))))
        for m in GENERICO.finditer(linha):
            valor = m.group(2)
            if not FALSOS.match(valor) and not any(p.search(linha) for _, p in PADROES):
                achados.append(("AVISO", caminho, i, f"atribuição de {m.group(1).lower()}", mascarar(valor)))
    return achados


def main():
    como_json = "--json" in sys.argv[1:]
    caminhos = [a for a in sys.argv[1:] if a != "--json"]
    for c in caminhos:
        if not os.path.exists(c):
            print(f"ERRO: não encontrado: {c}")
            return 2
    achados = [a for c in listar(caminhos) for a in analisar(c)]
    falhas = [a for a in achados if a[0] == "FALHA"]
    if como_json:
        print(json.dumps([{"nivel": n, "arquivo": c, "linha": li, "tipo": t, "valor": v} for n, c, li, t, v in achados],
                         ensure_ascii=False, indent=2))
    else:
        for n, c, li, t, v in sorted(achados, key=lambda a: (a[0] != "FALHA", a[1], a[2])):
            print(f"{n}: {c}:{li}: {t} {v}".rstrip())
        print(f"Segredos: {len(falhas)} falha(s), {len(achados) - len(falhas)} aviso(s)")
        print("REPROVADO" if falhas else "APROVADO")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
