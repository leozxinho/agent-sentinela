---
name: registrar-decisao
user-invocable: false
description: Registra decisões de arquitetura como ADR (Architecture Decision Record) - contexto, decisão, consequências, alternativas e como verificar - com numeração e índice feitos por script (adr.py). Use quando o usuário escolher uma proposta de arquitetura do relatório do sentinela, quando o --dev tomar uma decisão difícil de reverter (contrato, banco, framework, quebra de contrato aceita, padrão de integração) ou quando pedirem para documentar uma decisão.
argument-hint: "<decisão em uma frase> [--substitui N]"
---

# Registrar decisão (ADR)

Decisão: $ARGUMENTS

Um ADR explica **por que** a arquitetura é como é, para quem chegar depois. Scripts em `../sentinela/scripts/` (`$S`).

## Quando registrar
- Registre: decisão difícil de reverter (banco, contrato de API, framework, modelo de integração), que afeta vários componentes ou times, com custo, performance ou segurança relevantes, que foi debatida, ou que muda uma direção anterior.
- Não registre: escolha rotineira de implementação, decisão trivialmente reversível, prática já documentada.

## Fluxo
1. **Consentimento**: ADR é documentação do projeto (fora de `.sentinela/`). Pergunte antes de criar: "Quer que eu registre essa decisão como ADR em `<python3 $S/adr.py pasta>`?". Em auditoria sem `--fix`, só com o "sim" do usuário.
2. Veja os existentes: `python3 $S/adr.py lista` (decisão que contradiz um ADR aceito: aponte e proponha `--substitui N`).
3. Crie: `python3 $S/adr.py novo "<título curto>" --status proposto|aceito [--substitui N]`. Use `aceito` só quando o usuário já decidiu (proposta escolhida no relatório, quebra de contrato aceita no `spec.md`).
4. Preencha o arquivo criado, sem inventar:
   - **Contexto**: o problema e as forças, com evidência (achados do sentinela com id, arquivos, requisitos R/RNF).
   - **Decisão**: uma frase na voz ativa.
   - **Consequências**: positivas, negativas (o que fica mais difícil ou caro, riscos novos) e neutras (decisões seguintes).
   - **Alternativas**: as consideradas (no relatório, a outra proposta) com prós e o motivo da recusa.
   - **Como verificar**: teste, regra de imports (`check-imports.sh`), verificação do catálogo (`arq-0xx`) ou padrão do `varrer.py` que mostra se a decisão está sendo seguida.
   Decisão sobre dependências entre módulos: proponha também a regra em `.sentinela/arquitetura.yml` com `motivo: ADR-<N>` (conferida por `codekb.py regras` na CI), com o consentimento do usuário.
5. Mudar status depois: `python3 $S/adr.py status <N> aceito|obsoleto`.
6. `python3 $S/adr.py verificar`: todo ADR aceito precisa de uma forma de verificar (regra que o cite, ou teste/script existente).

## Regras
- Números nunca são reutilizados; ADR substituído fica no histórico, marcado.
- Escreva para um leitor sem contexto. Sem jargão interno não explicado.
- Não registre segredos nem dados pessoais.
