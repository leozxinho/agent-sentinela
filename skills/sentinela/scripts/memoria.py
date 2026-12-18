#!/usr/bin/env python3
"""Memória do sentinela em três níveis: organização, time e projeto.

  org      $SENTINELA_ORG ou ~/.sentinela/org.md   padrões seus ou da empresa, valem em todo projeto
  time     .sentinela/time.md                       práticas do time, versionado no repositório
  projeto  .sentinela/aprendizados.md               regras deste projeto (o arquivo de aprendizados de sempre)

Precedência: projeto > time > org (o mais específico vence), exceto regra marcada [obrigatório] na org,
que nenhum nível abaixo substitui (ex.: política de segurança da empresa).

Uso (na raiz do projeto):
  memoria.py ler                                       todas as regras, com nível e precedência
  memoria.py adicionar org|time|projeto "<regra>" [--secao "<nome>"]
  memoria.py onde                                      caminhos de cada nível

Regra: uma linha, até 300 caracteres. Só grave depois de mostrar a linha ao usuário e ele confirmar.
Saída: 0 ok | 2 uso inválido.
"""
import datetime
import os
import re
import sys
from pathlib import Path

NIVEIS = ("org", "time", "projeto")


def caminhos():
    return {
        "org": Path(os.environ.get("SENTINELA_ORG") or Path.home() / ".sentinela" / "org.md"),
        "time": Path(".sentinela") / "time.md",
        "projeto": Path(".sentinela") / "aprendizados.md",
    }


def regras(arq):
    """[(seção, regra)] das linhas de lista do arquivo."""
    out, secao = [], "Geral"
    try:
        linhas = arq.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for linha in linhas:
        m = re.match(r"#{2,}\s+(.+)", linha)
        if m:
            secao = m.group(1).strip()
        elif re.match(r"\s*[-*]\s+\S", linha):
            out.append((secao, linha.strip()[2:].strip()))
    return out


def sair(msg, codigo=2):
    print(msg)
    sys.exit(codigo)


def main():
    args = sys.argv[1:]
    if not args:
        sair(__doc__)
    cam = caminhos()
    if args[0] == "onde":
        for n in NIVEIS:
            print(f"{n:8} {cam[n]}{'' if cam[n].is_file() else '  (não existe)'}")
    elif args[0] == "ler":
        total = 0
        for n in NIVEIS:
            itens = regras(cam[n])
            if not itens:
                continue
            total += len(itens)
            print(f"## {n} ({cam[n]})")
            secao = None
            for s, r in itens:
                if s != secao:
                    print(f"### {s}")
                    secao = s
                print(f"- {r}")
        if not total:
            print("Nenhuma regra registrada (org, time ou projeto).")
        else:
            print("\nPrecedência: projeto > time > org; regra [obrigatório] da org não é substituída.")
    elif args[0] == "adicionar":
        if len(args) < 3 or args[1] not in NIVEIS:
            sair(__doc__)
        nivel, resto = args[1], args[2:]
        secao = "Geral"
        if "--secao" in resto:
            i = resto.index("--secao")
            if i + 1 >= len(resto):
                sair("ERRO: --secao sem nome.")
            secao = resto[i + 1].strip()
            del resto[i:i + 2]
        regra = " ".join(resto).strip()
        if not regra or "\n" in regra or len(regra) > 300 or not secao or "\n" in secao:
            sair("ERRO: regra vazia, com quebra de linha ou maior que 300 caracteres.")
        arq = cam[nivel]
        arq.parent.mkdir(parents=True, exist_ok=True)
        texto = arq.read_text(encoding="utf-8") if arq.is_file() else f"# Memória do sentinela: {nivel}\n"
        linha = f"- {datetime.date.today().isoformat()} {regra}"
        cab = re.search(rf"^## {re.escape(secao)}\s*$", texto, re.M)
        if cab:
            prox = re.search(r"^## ", texto[cab.end():], re.M)
            fim = cab.end() + (prox.start() if prox else len(texto) - cab.end())
            bloco = texto[:fim].rstrip("\n")
            texto = bloco + "\n" + linha + "\n" + ("\n" + texto[fim:] if texto[fim:].strip() else "")
        else:
            texto = texto.rstrip("\n") + f"\n\n## {secao}\n{linha}\n"
        arq.write_text(texto, encoding="utf-8")
        print(f"{arq}: {linha}")
    else:
        sair(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
