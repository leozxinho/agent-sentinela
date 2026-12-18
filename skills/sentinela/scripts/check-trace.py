#!/usr/bin/env python3
"""Gate de rastreabilidade do sentinela: requisito -> critério de aceite -> teste.

Uso (na raiz do projeto): check-trace.py .sentinela/<slug>
Saída: 0 APROVADO (pode ter avisos) | 1 REPROVADO | 2 spec.md ausente ou sem IDs

Convenções (dev-pipeline):
- spec.md, seção "Requisitos": cada requisito começa com o ID, ex.: "- R1: ...".
- spec.md, seção "Critérios de aceite": "- CA1 (R1): ...". Um critério pode citar vários requisitos.
- testes.md: uma linha por critério com o teste que o prova, ex.:
  "| CA1 | tests/test_cameras.py::test_lista_vazia | ... |"

FALHA: requisito sem critério; critério sem requisito válido; critério ausente do testes.md;
critério cujo teste não existe (arquivo inexistente, ou função após :: não encontrada no arquivo).
AVISO: critério citado no testes.md que não existe no spec.md.
"""
import os
import re
import sys

R_ID = re.compile(r"\bR(\d+)\b")
CA_ID = re.compile(r"\bCA(\d+)\b")
TESTE = re.compile(r"([\w./-]+\.\w+)(?:::([\w.\[\]-]+))?")


def secoes(texto):
    atual, out = "", {}
    for linha in texto.splitlines():
        m = re.match(r"#{2,}\s+(.*)", linha)
        if m:
            atual = m.group(1).strip().lower()
            continue
        out.setdefault(atual, []).append(linha)
    return out


def achar(secs, prefixo):
    for nome, linhas in secs.items():
        if nome.startswith(prefixo):
            return linhas
    return []


def definidos(linhas, padrao):
    """IDs que abrem um item de lista ou linha de tabela."""
    ids = {}
    for linha in linhas:
        m = re.match(r"\s*(?:[-*]|\d+\.|\|)?\s*\**" + padrao.pattern, linha)
        if m:
            ids[m.group(1)] = linha
    return ids


def teste_existe(arquivo, funcao):
    if not os.path.isfile(arquivo):
        return False
    if not funcao:
        return True
    nome = funcao.split("[")[0].split(".")[-1]
    with open(arquivo, encoding="utf-8", errors="replace") as f:
        return re.search(r"\b" + re.escape(nome) + r"\b", f.read()) is not None


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    pasta = sys.argv[1]
    try:
        spec = open(os.path.join(pasta, "spec.md"), encoding="utf-8").read()
    except FileNotFoundError:
        print(f"ERRO: {pasta}/spec.md não encontrado.")
        sys.exit(2)
    secs = secoes(spec)
    reqs = definidos(achar(secs, "requisitos"), R_ID)
    cas = definidos(achar(secs, "critérios de aceite") or achar(secs, "criterios de aceite"), CA_ID)
    if not reqs or not cas:
        print("ERRO: spec.md sem IDs. Use '- R1: ...' em Requisitos e '- CA1 (R1): ...' em Critérios de aceite.")
        sys.exit(2)

    falhas, avisos = [], []
    cobertos = set()
    for ca, linha in cas.items():
        refs = set(R_ID.findall(linha)) & set(reqs)
        if not refs:
            falhas.append(f"CA{ca} não cita nenhum requisito existente (ex.: 'CA{ca} (R1)').")
        cobertos |= refs
    for r in sorted(set(reqs) - cobertos, key=int):
        falhas.append(f"R{r} sem critério de aceite.")

    try:
        mapa = open(os.path.join(pasta, "testes.md"), encoding="utf-8").read().splitlines()
    except FileNotFoundError:
        mapa = None
        falhas.append("testes.md não encontrado (mapa critério -> teste).")

    if mapa is not None:
        por_ca = {}
        for linha in mapa:
            for ca in CA_ID.findall(linha):
                por_ca.setdefault(ca, []).append(linha)
        for ca in sorted(set(por_ca) - set(cas), key=int):
            avisos.append(f"CA{ca} está no testes.md mas não no spec.md.")
        for ca in sorted(cas, key=int):
            linhas = por_ca.get(ca)
            if not linhas:
                falhas.append(f"CA{ca} ausente do testes.md.")
                continue
            refs = [m for lin in linhas for m in TESTE.findall(lin) if not m[0].endswith(".md")]
            if not refs:
                falhas.append(f"CA{ca}: linha do testes.md sem caminho de teste (ex.: tests/test_x.py::test_y).")
            elif not any(teste_existe(a, f) for a, f in refs):
                alvos = ", ".join(a + (f"::{f}" if f else "") for a, f in refs)
                falhas.append(f"CA{ca}: teste não encontrado ({alvos}).")

    print(f"Rastreabilidade: {len(reqs)} requisitos, {len(cas)} critérios de aceite.")
    for f in falhas:
        print(f"FALHA: {f}")
    for a in avisos:
        print(f"AVISO: {a}")
    print("REPROVADO" if falhas else "APROVADO")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
