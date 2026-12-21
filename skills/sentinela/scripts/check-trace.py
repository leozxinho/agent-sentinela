#!/usr/bin/env python3
"""Gate de rastreabilidade do sentinela: requisito -> critério de aceite -> teste.

Uso (na raiz do projeto): check-trace.py .sentinela/<slug> [--spec]
  --spec: confere só spec.md, openapi.yaml e o diagnóstico (gate das etapas 2 e 3, antes do mapa de testes)
Saída: 0 APROVADO (pode ter avisos) | 1 REPROVADO | 2 spec.md ausente ou sem IDs

Convenções (dev-pipeline):
- spec.md, seção "Requisitos": cada requisito começa com o ID, ex.: "- R1: ...".
- spec.md, seção "Critérios de aceite": "- CA1 (R1): ...". Um critério pode citar vários requisitos.
- testes.md: uma linha por critério com o teste que o prova, ex.:
  "| CA1 | tests/test_cameras.py::test_lista_vazia | ... |"

- spec.md, seção "Requisitos não funcionais" (opcional): "- RNF1: p95 < 300 ms em GET /x; verificação: CA4"
  ou "...; verificação: não validado (exige carga)". A meta precisa de número.
- openapi.yaml na pasta (opcional): cada operação cita os requisitos que a justificam em `x-requisitos: [R1]`
  ou no summary/description ("R1"). Rota sem requisito é escopo que ninguém pediu.
- estado.md, seção "Diagnóstico" (opcional): cada afirmação termina com a origem: [código: arq:linha], [usuário],
  [aprendizado], [aidlc: ...] ou [suposição].

FALHA: requisito sem critério; critério sem requisito válido; critério ausente do testes.md;
critério cujo teste não existe (arquivo inexistente, ou função após :: não encontrada no arquivo);
RNF sem número ou sem verificação; operação do openapi.yaml sem requisito ou citando requisito inexistente.
AVISO: critério citado no testes.md que não existe no spec.md; afirmação do diagnóstico sem origem;
suposições do diagnóstico (listadas para o usuário confirmar).
"""
import os
import re
import sys

R_ID = re.compile(r"\bR(\d+)\b")
RNF_ID = re.compile(r"\bRNF(\d+)\b")
ORIGEM = re.compile(r"\[(código|codigo|usuário|usuario|aprendizado|aidlc|suposição|suposicao)\b[^\]]*\]\s*\.?\s*$", re.I)
METODOS = {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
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


def rotas_sem_requisito(pasta, reqs):
    arq = next((os.path.join(pasta, n) for n in ("openapi.yaml", "openapi.yml", "openapi.json")
                if os.path.isfile(os.path.join(pasta, n))), None)
    if not arq:
        return []
    try:
        import yaml
        with open(arq, encoding="utf-8") as f:
            doc = yaml.safe_load(f) or {}
    except ImportError:
        print("AVISO: PyYAML ausente; rotas do openapi.yaml não conferidas contra os requisitos.")
        return []
    except Exception as e:  # noqa: BLE001 - YAML inválido: o tipo do erro do parser varia
        return [f"{arq} ilegível: {e}"]
    falhas = []
    for rota, ops in (doc.get("paths") or {}).items():
        for metodo, op in (ops or {}).items():
            if metodo.lower() not in METODOS or not isinstance(op, dict):
                continue
            citados = {str(x).removeprefix("R") for x in op.get("x-requisitos") or []}
            citados |= set(R_ID.findall(f"{op.get('summary', '')} {op.get('description', '')}"))
            citados |= {f"NF{x}" for x in RNF_ID.findall(f"{op.get('summary', '')} {op.get('description', '')}")}
            nome = f"{metodo.upper()} {rota}"
            if not citados:
                falhas.append(f"{nome} não cita requisito (x-requisitos: [R1]): escopo que ninguém pediu?")
            elif not citados & reqs:
                falhas.append(f"{nome} cita requisito inexistente ({', '.join(sorted(citados))}).")
    return falhas


def origens_do_diagnostico(pasta):
    try:
        with open(os.path.join(pasta, "estado.md"), encoding="utf-8") as f:
            texto = f.read()
    except FileNotFoundError:
        return []
    linhas = achar(secoes(texto), "diagnóstico") or achar(secoes(texto), "diagnostico")
    itens = [lin.strip() for lin in linhas if re.match(r"\s*[-*]\s+\S", lin)]
    avisos = [f"diagnóstico sem origem: {i[:90]}" for i in itens if not ORIGEM.search(i)]
    supos = [i for i in itens if re.search(r"\[suposi[cç][aã]o", i, re.I)]
    if supos:
        avisos.append(f"{len(supos)} suposição(ões) no diagnóstico: confirme com o usuário antes do spec.")
    return avisos


def main():
    args = sys.argv[1:]
    so_spec = "--spec" in args
    args = [a for a in args if a != "--spec"]
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    pasta = args[0]
    try:
        with open(os.path.join(pasta, "spec.md"), encoding="utf-8") as f:
            spec = f.read()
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
    rnfs = definidos(achar(secs, "requisitos não funcionais") or achar(secs, "requisitos nao funcionais"), RNF_ID)
    cobertos, rnf_cobertos = set(), set()
    for ca, linha in cas.items():
        refs = set(R_ID.findall(linha)) & set(reqs)
        refs_nf = set(RNF_ID.findall(linha)) & set(rnfs)
        if not refs and not refs_nf:
            falhas.append(f"CA{ca} não cita nenhum requisito existente (ex.: 'CA{ca} (R1)').")
        cobertos |= refs
        rnf_cobertos |= refs_nf
    for r in sorted(set(reqs) - cobertos, key=int):
        falhas.append(f"R{r} sem critério de aceite.")
    for n, linha in sorted(rnfs.items(), key=lambda x: int(x[0])):
        corpo = linha.split(":", 1)[1] if ":" in linha else ""
        if not re.search(r"\d", corpo.split("verificação")[0]):
            falhas.append(f"RNF{n} sem meta medível (precisa de número: p95 < 300 ms, 99,9%, 50 rps).")
        if n not in rnf_cobertos and not re.search(r"verifica[cç][aã]o\s*:", linha, re.I):
            falhas.append(f"RNF{n} sem verificação (cite-o num critério ou escreva 'verificação: ...').")
    falhas += rotas_sem_requisito(pasta, set(reqs) | {f"NF{x}" for x in rnfs})
    avisos += origens_do_diagnostico(pasta)

    try:
        mapa = None
        if not so_spec:
            with open(os.path.join(pasta, "testes.md"), encoding="utf-8") as f:
                mapa = f.read().splitlines()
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

    print(f"Rastreabilidade: {len(reqs)} requisitos, {len(rnfs)} não funcionais, {len(cas)} critérios de aceite.")
    for f in falhas:
        print(f"FALHA: {f}")
    for a in avisos:
        print(f"AVISO: {a}")
    print("REPROVADO" if falhas else "APROVADO")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
