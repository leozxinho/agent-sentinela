#!/usr/bin/env python3
"""Segurança dos workflows do GitHub Actions.

Uso: check-workflows.py [pasta ou arquivo ...] [--json]   (padrão: .github/workflows)

FALHA:
- pull_request_target ou workflow_run com checkout do código do PR (ref github.event.pull_request.head.*,
  github.head_ref ou refs/pull/): código não confiável rodando com segredos e token de escrita.
- expressão controlada por quem abre o PR/issue interpolada direto em `run:` (injeção de script):
  github.event.(issue|pull_request|comment|review|discussion|head_commit|commits|pages).* (title, body,
  head.ref, label, message, author...) e github.head_ref.
- permissions: write-all.
- action de terceiros em branch móvel (@main, @master, @dev, @latest).
AVISO:
- workflow sem `permissions` no topo (usa o padrão do repositório, muitas vezes escrita).
- action de terceiros fixada por tag (@v4) e não por SHA de 40 caracteres.
- LOW: action oficial (actions/, github/) fixada por tag.
- secrets em `env` do workflow inteiro (expõe a todos os jobs e passos).
Saída: 0 aprovado | 1 reprovado | 2 erro (YAML inválido, PyYAML ausente, pasta inexistente).
"""
import json
import os
import re
import sys

PERIGO = re.compile(r"\$\{\{\s*(github\.event\.(issue|pull_request|comment|review|review_comment|discussion|head_commit|"
                    r"commits|pages)\.[\w.\[\]*]*(title|body|ref|label|message|name|email|default_branch|page_name)"
                    r"[\w.]*|github\.head_ref)\s*\}\}")
CHECKOUT_PR = re.compile(r"github\.event\.pull_request\.head\.|github\.head_ref|refs/pull/")
MOVEL = re.compile(r"@(main|master|dev|develop|latest|HEAD)$")
SHA = re.compile(r"@[0-9a-f]{40}$")


def carregar(caminho):
    import yaml
    with open(caminho, encoding="utf-8") as f:
        return yaml.safe_load(f)


def gatilhos(wf):
    on = wf.get("on", wf.get(True))  # PyYAML lê "on:" como True
    if isinstance(on, str):
        return {on}
    if isinstance(on, list):
        return set(on)
    return set(on or {})


def analisar(caminho):
    falhas, avisos = [], []
    try:
        wf = carregar(caminho)
    except Exception as e:  # noqa: BLE001 - YAML inválido levanta tipos variados
        return [f"{caminho}: YAML inválido ({e})"], [], True
    if not isinstance(wf, dict):
        return [], [], False
    nome = caminho
    perigosos = gatilhos(wf) & {"pull_request_target", "workflow_run"}
    if "permissions" not in wf:
        avisos.append(f"{nome}: sem `permissions` no topo (defina o mínimo, ex.: contents: read)")
    elif wf["permissions"] == "write-all":
        falhas.append(f"{nome}: permissions: write-all")
    env_global = json.dumps(wf.get("env") or {})
    if "secrets." in env_global:
        avisos.append(f"{nome}: secrets no `env` do workflow inteiro; mova para o passo que usa")
    for jid, job in (wf.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        if job.get("permissions") == "write-all":
            falhas.append(f"{nome} job {jid}: permissions: write-all")
        for i, passo in enumerate(job.get("steps") or [], 1):
            if not isinstance(passo, dict):
                continue
            onde = f"{nome} job {jid} passo {i}" + (f" ({passo['name']})" if passo.get("name") else "")
            uses = str(passo.get("uses") or "")
            if uses and not uses.startswith(("./", "docker://")):
                dono = uses.split("/")[0]
                if MOVEL.search(uses):
                    falhas.append(f"{onde}: `{uses}` em branch móvel; fixe por SHA")
                elif not SHA.search(uses.split()[0]) and dono not in ("actions", "github"):
                    avisos.append(f"{onde}: `{uses}` fixada por tag; prefira o SHA de 40 caracteres")
                elif not SHA.search(uses.split()[0]):
                    avisos.append(f"{onde}: LOW `{uses}` (action oficial) fixada por tag; o SHA com a versão no "
                                  "comentário evita mudança silenciosa")
            if perigosos and uses.startswith("actions/checkout") and CHECKOUT_PR.search(json.dumps(passo.get("with") or {})):
                falhas.append(f"{onde}: {'/'.join(sorted(perigosos))} com checkout do código do PR "
                              "(código não confiável com segredos e token de escrita)")
            run = str(passo.get("run") or "")
            for m in PERIGO.finditer(run):
                falhas.append(f"{onde}: `{m.group(0)}` interpolado em run: (injeção de script); passe por env: e use \"$VAR\"")
    return falhas, avisos, False


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    como_json = "--json" in sys.argv[1:]
    try:
        import yaml  # noqa: F401
    except ImportError:
        print("ERRO: PyYAML não instalado (pip install pyyaml).")
        return 2
    alvos = args or [".github/workflows"]
    arquivos = []
    for a in alvos:
        if os.path.isdir(a):
            arquivos += [os.path.join(a, n) for n in sorted(os.listdir(a)) if n.endswith((".yml", ".yaml"))]
        elif os.path.isfile(a):
            arquivos.append(a)
        else:
            print(f"ERRO: não encontrado: {a}")
            return 2
    falhas, avisos, invalido = [], [], False
    for arq in arquivos:
        f, a, inv = analisar(arq)
        falhas += f
        avisos += a
        invalido |= inv
    if como_json:
        print(json.dumps({"arquivos": arquivos, "falhas": falhas, "avisos": avisos}, ensure_ascii=False, indent=2))
    else:
        print(f"Workflows: {len(arquivos)}")
        for f in falhas:
            print(f"FALHA: {f}")
        for a in avisos:
            print(f"AVISO: {a}")
        print("ERRO" if invalido else "REPROVADO" if falhas else "APROVADO")
    return 2 if invalido else 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
