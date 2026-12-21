#!/usr/bin/env python3
"""Gate do plano de migração (perfil migracao): .sentinela/<slug>/migracao.md.

Uso: check-migracao.py .sentinela/<slug>
Seções obrigatórias e não vazias (modelo em references/disciplinas.md):
  O que muda e quem usa · Janela de compatibilidade · Sequência · Volta · Falha no meio · Contração · Verificação
Confere também:
  - Sequência cita expandir, migrar, verificar e contrair, nessa ordem;
  - Volta não diz "sem volta"/"não há"; migração irreversível só com "irreversível" e "aceito pelo usuário";
  - Contração é passo separado, só com pedido explícito do usuário;
  - nada no plano manda o sentinela aplicar a migração no banco (o usuário aplica).
Saída: 0 APROVADO | 1 REPROVADO | 2 arquivo ausente.
"""
import os
import re
import sys
import unicodedata

SECOES = [("o que muda", "O que muda e quem usa"), ("janela", "Janela de compatibilidade"),
          ("sequencia", "Sequência"), ("volta", "Volta (rollback)"), ("falha", "Falha no meio"),
          ("contracao", "Contração"), ("verificacao", "Verificação")]
ESTAGIOS = ["expandir", "migrar", "verificar", "contrair"]


def norm(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    try:
        with open(os.path.join(sys.argv[1], "migracao.md"), encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        print(f"migracao.md não encontrado em {sys.argv[1]}.")
        return 2
    sec, atual = {}, None
    for linha in texto.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", linha)
        if m:
            atual = norm(m.group(1))
            sec[atual] = []
        elif atual is not None and linha.strip():
            sec[atual].append(linha)
    falhas = []
    corpo = {}
    for chave, nome in SECOES:
        achada = next((k for k in sec if k.startswith(chave)), None)
        if achada is None:
            falhas.append(f"seção '{nome}' ausente.")
        elif not sec[achada]:
            falhas.append(f"seção '{nome}' vazia.")
        corpo[chave] = norm("\n".join(sec.get(achada, []))) if achada else ""
    seq = corpo["sequencia"]
    if seq:
        pos = [seq.find(e) for e in ESTAGIOS]
        faltam = [e for e, p in zip(ESTAGIOS, pos, strict=True) if p < 0]
        if faltam:
            falhas.append(f"Sequência sem os estágios: {', '.join(faltam)}.")
        elif pos != sorted(pos):
            falhas.append("Sequência fora da ordem expandir → migrar → verificar → contrair.")
    volta = corpo["volta"]
    if volta and re.search(r"sem volta|nao ha|nenhum|n/a", volta):
        if not ("irreversivel" in volta and "aceito pelo usuario" in volta):
            falhas.append("sem caminho de volta: descreva o rollback ou registre 'irreversível, aceito pelo usuário'.")
    contr = corpo["contracao"]
    if contr and not re.search(r"pedido explicito|separad|autoriza", contr):
        falhas.append("Contração precisa ser passo separado, só com pedido explícito do usuário.")
    if re.search(r"sentinela (aplica|executa|roda) (a )?migra", norm(texto)):
        falhas.append("o sentinela não aplica migração em banco; quem aplica é o usuário.")
    for f in falhas:
        print(f"FALHA: {f}")
    print("REPROVADO" if falhas else "APROVADO")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
