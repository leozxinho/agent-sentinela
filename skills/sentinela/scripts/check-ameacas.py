#!/usr/bin/env python3
"""Gate do modelo de ameaças (skill modelagem-ameacas): .sentinela/<slug>/ameacas.md.

Uso: check-ameacas.py .sentinela/<slug>
Confere:
  - "Diagrama de fluxo de dados" com bloco mermaid e fronteira de confiança (subgraph ou a palavra fronteira);
  - tabela "Ameaças": STRIDE válido (S, T, R, I, D ou E), risco alto/médio/baixo;
  - toda ameaça de risco ALTO tem mitigação e cita um R/CA que existe no spec.md, ou está aceita na seção
    "Risco residual e aceites" (linha com o número da ameaça e a palavra aceit...);
  - o arquivo pode declarar "Modelo de ameaças não aplicável: <motivo>" (aprova, com o motivo).
Saída: 0 APROVADO | 1 REPROVADO | 2 arquivo ausente ou sem a tabela.
"""
import os
import re
import sys
import unicodedata

STRIDE = set("STRIDE")


def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def secoes(texto):
    out, atual = {}, None
    for linha in texto.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", linha)
        if m:
            atual = sem_acento(m.group(1))
            out[atual] = []
        elif atual is not None:
            out[atual].append(linha)
    return out


def achar(sec, prefixo):
    return next((v for k, v in sec.items() if k.startswith(prefixo)), None)


def ids_do_spec(pasta):
    try:
        with open(os.path.join(pasta, "spec.md"), encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return None
    return set(re.findall(r"^\s*-\s*\**((?:R|RNF|CA)\d+)\b", texto, re.M))


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    pasta = sys.argv[1]
    try:
        with open(os.path.join(pasta, "ameacas.md"), encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        print(f"ameacas.md não encontrado em {pasta}.")
        return 2
    na = re.search(r"modelo de amea[cç]as n[aã]o aplic[aá]vel\s*:?\s*(.*)", texto, re.I)
    if na:
        motivo = na.group(1).strip()
        if len(motivo) < 10:
            print("FALHA: 'não aplicável' sem motivo.\nREPROVADO")
            return 1
        print(f"Não aplicável: {motivo}\nAPROVADO")
        return 0
    sec = secoes(texto)
    falhas, avisos = [], []
    diagrama = "\n".join(achar(sec, "diagrama") or [])
    if "```mermaid" not in diagrama:
        falhas.append("seção 'Diagrama de fluxo de dados' sem bloco mermaid.")
    elif not re.search(r"subgraph|fronteira", diagrama, re.I):
        falhas.append("diagrama sem fronteira de confiança (use subgraph ou nomeie a fronteira).")
    tabela = achar(sec, "ameacas")
    linhas = [li for li in tabela or [] if li.strip().startswith("|")]
    if len(linhas) < 2:
        print("Seção 'Ameaças' sem tabela.")
        return 2
    cab = [sem_acento(c.strip()) for c in linhas[0].strip().strip("|").split("|")]

    def col(nome):
        return next((i for i, c in enumerate(cab) if c.startswith(nome)), None)

    i_num, i_stride, i_risco = col("#"), col("stride"), col("risco")
    i_mit, i_req = col("mitiga"), col("requisito")
    if None in (i_stride, i_risco, i_mit, i_req):
        print("Tabela de ameaças sem as colunas STRIDE, Risco, Mitigação e Requisito/CA.")
        return 2
    residual = sem_acento("\n".join(achar(sec, "risco residual") or []))
    spec = ids_do_spec(pasta)
    if spec is None:
        avisos.append("spec.md ausente: não deu para conferir se os R/CA citados existem.")
    altos = 0
    for li in linhas[2:]:
        c = [x.strip() for x in li.strip().strip("|").split("|")]
        if len(c) < len(cab):
            continue
        num = c[i_num] if i_num is not None else "?"
        letras = set(re.sub(r"[^A-Za-z]", "", c[i_stride]).upper())
        if not letras or not letras <= STRIDE:
            falhas.append(f"ameaça {num}: STRIDE '{c[i_stride]}' inválido (use S, T, R, I, D ou E).")
        risco = sem_acento(c[i_risco])
        if not re.match(r"(alto|alta|medio|media|baixo|baixa)", risco):
            falhas.append(f"ameaça {num}: risco '{c[i_risco]}' (use alto, médio ou baixo).")
            continue
        if not risco.startswith("alt"):
            continue
        altos += 1
        aceita = re.search(rf"(^|\D){re.escape(num)}(\D|$).*aceit|aceit.*(^|\D){re.escape(num)}(\D|$)", residual)
        if aceita:
            continue
        citados = set(re.findall(r"\b(?:R|RNF|CA)\d+\b", c[i_req]))
        if not c[i_mit] or c[i_mit] in ("-", "—"):
            falhas.append(f"ameaça {num} (risco alto) sem mitigação nem aceite em 'Risco residual e aceites'.")
        elif not citados:
            falhas.append(f"ameaça {num} (risco alto): mitigação não virou requisito ou critério (cite R/CA).")
        elif spec is not None and citados - spec:
            falhas.append(f"ameaça {num}: cita {', '.join(sorted(citados - spec))}, que não existe no spec.md.")
    for a in avisos:
        print(f"AVISO: {a}")
    for f in falhas:
        print(f"FALHA: {f}")
    print(f"Ameaças: {max(len(linhas) - 2, 0)} · risco alto: {altos}")
    print("REPROVADO" if falhas else "APROVADO")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
