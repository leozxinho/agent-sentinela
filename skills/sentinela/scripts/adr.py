#!/usr/bin/env python3
"""Registros de decisão de arquitetura (ADR): numeração, modelo e índice, sem depender do modelo.

Uso (na raiz do projeto):
  adr.py pasta                                   pasta dos ADRs (existente ou a padrão docs/adr)
  adr.py lista                                   número, status e título de cada ADR
  adr.py novo "<título>" [--status proposto|aceito] [--substitui N]
                                                 cria o próximo ADR com o modelo e atualiza o índice;
                                                 --substitui marca o ADR N como "Substituído por"
  adr.py status <N> proposto|aceito|obsoleto     muda o status de um ADR e atualiza o índice
  adr.py verificar                               todo ADR aceito diz como verificar que está sendo seguido:
                                                 regra em .sentinela/arquitetura.yml que cita o ADR (motivo),
                                                 ou teste/script/arquivo existente citado em "Como verificar"

Números nunca são reutilizados. Detecta pastas comuns (docs/adr, docs/decisions, architecture/decisions...)
e o estilo de nome já usado (0001-titulo.md ou ADR-001-titulo.md). Imprime o caminho criado.
Só escreva ADRs com o consentimento do usuário: é documentação do projeto, não de .sentinela/.
Saída: 0 ok | 1 recusado (ou, em verificar, ADR aceito sem verificação) | 2 uso inválido.
"""
import datetime
import re
import sys
import unicodedata
from pathlib import Path

CANDIDATAS = ["docs/adr", "docs/adrs", "doc/adr", "docs/decisions", "docs/architecture/decisions",
              "architecture/decisions", "adr", "decisions"]
STATUS = {"proposto": "Proposto", "aceito": "Aceito", "obsoleto": "Obsoleto"}
NOME = re.compile(r"^(ADR-)?(\d{3,4})-[\w.-]+\.md$", re.I)

MODELO = """# ADR-{num}: {titulo}

## Status
{status}

## Data
{data}

## Contexto
<!-- O problema e as forças em jogo: restrições técnicas, requisitos (cite R/RNF), prazo, time, conformidade.
     Escreva para quem entrar no time depois e não viu a discussão. Cite evidências (arquivos, achados do sentinela). -->

## Decisão
<!-- Uma frase na voz ativa: "Vamos usar X para Y". -->

## Consequências
### Positivas
-
### Negativas
-
### Neutras e decisões seguintes
-

## Alternativas consideradas
### <Alternativa 1>
- Prós:
- Contras (por que não):

## Como verificar
<!-- Como saber que a decisão está sendo seguida: regra em .sentinela/arquitetura.yml com motivo citando este ADR
     (conferida por codekb.py regras), teste, regra de import (check-imports.sh) ou verificação do catálogo. -->

## Referências
-
"""


def sair(msg, codigo=1):
    print(msg)
    sys.exit(codigo)


def pasta():
    for c in CANDIDATAS:
        if Path(c).is_dir():
            return Path(c)
    return Path(CANDIDATAS[0])


def adrs(dirp):
    out = []
    if dirp.is_dir():
        for f in sorted(dirp.iterdir()):
            m = NOME.match(f.name)
            if m:
                texto = f.read_text(encoding="utf-8", errors="replace")
                titulo = next((li.split(":", 1)[-1].strip() for li in texto.splitlines() if li.startswith("# ")), f.stem)
                st = re.search(r"^## Status\s*\n+(.+)$", texto, re.M)
                out.append({"num": int(m.group(2)), "arquivo": f, "titulo": titulo,
                            "status": st.group(1).strip() if st else "?", "prefixo": bool(m.group(1)),
                            "largura": len(m.group(2))})
    return out


def slug(titulo):
    t = unicodedata.normalize("NFKD", titulo.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "decisao"


def indice(dirp):
    linhas = ["# Registros de decisão (ADR)", "", "| ADR | Status | Título |", "|---|---|---|"]
    for a in adrs(dirp):
        linhas.append(f"| [{a['num']:0{a['largura']}d}]({a['arquivo'].name}) | {a['status']} | {a['titulo']} |")
    (dirp / "index.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def mudar_status(a, novo):
    texto = a["arquivo"].read_text(encoding="utf-8")
    texto, n = re.subn(r"(^## Status\s*\n+).+$", lambda m: m.group(1) + novo, texto, count=1, flags=re.M)
    if not n:
        sair(f"RECUSADO: {a['arquivo']} sem seção '## Status'.")
    a["arquivo"].write_text(texto, encoding="utf-8")


def verificar(dirp):
    try:
        regras = Path(".sentinela/arquitetura.yml").read_text(encoding="utf-8")
    except OSError:
        regras = ""
    aceitos = [a for a in adrs(dirp) if a["status"].lower().startswith("aceito")]
    sem, com = [], []
    for a in aceitos:
        texto = a["arquivo"].read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^## Como verificar\s*\n(.*?)(?=^## |\Z)", texto, re.M | re.S)
        corpo = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip() if m else ""
        nome = f"ADR-{a['num']:0{a['largura']}d}"
        if re.search(rf"ADR-0*{a['num']}\b", regras):
            com.append(f"{nome}: regra em .sentinela/arquitetura.yml (codekb.py regras)")
            continue
        caminhos = [c for c in re.findall(r"`([^`\s]+)`", corpo) if "/" in c or c.endswith((".py", ".sh", ".yml"))]
        existentes = [c for c in caminhos if Path(c.split("::")[0]).exists()]
        if existentes:
            com.append(f"{nome}: {', '.join(existentes)}")
        elif corpo and not caminhos:
            com.append(f"{nome}: verificação manual descrita (sem automação)")
        else:
            motivo = "caminhos citados não existem: " + ", ".join(caminhos) if caminhos else "'Como verificar' vazio"
            sem.append(f"{nome} ({a['titulo']}): {motivo}")
    for c in com:
        print(f"OK: {c}")
    for s_ in sem:
        print(f"FALHA: {s_}")
    print(f"ADRs aceitos: {len(aceitos)} · sem verificação: {len(sem)}")
    print("REPROVADO" if sem else "APROVADO")
    return 1 if sem else 0


def main():
    args = sys.argv[1:]
    if not args:
        sair(__doc__, 2)
    cmd, args = args[0], args[1:]
    dirp = pasta()
    if cmd == "pasta":
        print(dirp)
    elif cmd == "lista":
        lista = adrs(dirp)
        if not lista:
            print(f"Nenhum ADR em {dirp}.")
        for a in lista:
            print(f"{a['num']:0{a['largura']}d}  [{a['status']}]  {a['titulo']}  ({a['arquivo']})")
    elif cmd == "novo":
        status, substitui, titulo = "proposto", None, []
        while args:
            a = args.pop(0)
            if a == "--status":
                status = args.pop(0) if args else ""
            elif a == "--substitui":
                substitui = args.pop(0) if args else ""
            else:
                titulo.append(a)
        titulo = " ".join(titulo).strip()
        if not titulo or "\n" in titulo or len(titulo) > 120:
            sair("ERRO: título vazio, com quebra de linha ou maior que 120 caracteres.", 2)
        if status not in ("proposto", "aceito"):
            sair("ERRO: --status deve ser proposto ou aceito.", 2)
        lista = adrs(dirp)
        if substitui is not None:
            if not str(substitui).isdigit() or not any(a["num"] == int(substitui) for a in lista):
                sair(f"RECUSADO: ADR {substitui} não existe.")
        num = max((a["num"] for a in lista), default=0) + 1
        largura = lista[-1]["largura"] if lista else 4
        prefixo = "ADR-" if lista and lista[-1]["prefixo"] else ""
        dirp.mkdir(parents=True, exist_ok=True)
        arq = dirp / f"{prefixo}{num:0{largura}d}-{slug(titulo)}.md"
        texto = MODELO.format(num=f"{num:0{largura}d}", titulo=titulo, status=STATUS[status],
                              data=datetime.date.today().isoformat())
        if substitui is not None:
            antigo = next(a for a in lista if a["num"] == int(substitui))
            texto = texto.replace("## Contexto\n", f"## Contexto\nSubstitui o [ADR-{antigo['num']:0{antigo['largura']}d}]"
                                  f"({antigo['arquivo'].name}).\n", 1)
            mudar_status(antigo, f"Substituído pelo [ADR-{num:0{largura}d}]({arq.name})")
        arq.write_text(texto, encoding="utf-8")
        indice(dirp)
        print(arq)
    elif cmd == "verificar":
        return verificar(dirp)
    elif cmd == "status":
        if len(args) != 2 or not args[0].isdigit() or args[1] not in STATUS:
            sair(__doc__, 2)
        alvo = next((a for a in adrs(dirp) if a["num"] == int(args[0])), None)
        if not alvo:
            sair(f"RECUSADO: ADR {args[0]} não existe.")
        mudar_status(alvo, STATUS[args[1]])
        indice(dirp)
        print(f"{alvo['arquivo']}: {STATUS[args[1]]}")
    else:
        sair(__doc__, 2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
