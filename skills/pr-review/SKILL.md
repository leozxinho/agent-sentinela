---
name: pr-review
user-invocable: false
description: Revisa as alterações do Git com critério de engenharia sênior antes de abrir PR ou dar merge, separando bloqueantes, riscos em produção e sugestões opcionais, sempre com arquivo e linha reais - regra de negócio e bordas, erros e timeouts, concorrência, segurança, quebra de contrato de API (check-openapi-diff) e de camadas (check-imports). Use quando a pessoa pedir revisão das mudanças atuais, do diff ou pré-PR. Para auditoria completa com nota, use o sentinela --diff.
argument-hint: "[base opcional, ex.: main] [--curto]"
---

# Revisão de PR Sênior

Base: $ARGUMENTS (vazio = a mesma de `changed-files.sh`: `origin/HEAD`, `main` ou `master`).
Scripts do sentinela (`$S`): `../sentinela/scripts/`.

## Quando aplicar
Antes de abrir PR, antes de merge, ou quando a pessoa pedir revisão das alterações atuais. Revisão de conversa, rápida e focada no diff. Para auditoria completa com nota, histórico e todas as áreas: `/sentinela --diff [base]`.

## Fluxo obrigatório
1. **Escopo:** `bash $S/changed-files.sh [base]` (inclui mudanças não commitadas e arquivos novos) e `git diff <merge-base>` nesses arquivos. Revise só o que mudou de verdade; leia o código em volta apenas para entender o trecho alterado.
2. **Gates automáticos**, quando se aplicam:
   - Contrato OpenAPI versionado mudou: `python3 $S/check-openapi-diff.py <contrato> [base]`. Cada QUEBRA é bloqueante (com os consumidores afetados, se houver `api-consumers.yaml`).
   - Mudou import entre camadas ou criou módulo num projeto com camadas: `bash $S/check-imports.sh <pastas>`. Saída 1 é bloqueante.
   - Testes afetados pelo diff: rode só eles, com saída resumida. Nunca rode nada que acesse banco.
3. **Avalie de cima para baixo** (arquitetura e engenharia antes de código):
   - **Arquitetura**: a mudança respeita camadas e fronteiras? Mexe em contrato (API, eventos) ou no modelo de dados de forma compatível? Cria acoplamento novo, estado compartilhado entre réplicas ou dependência síncrona em cadeia?
   - **Engenharia**: os testes provam o comportamento novo? Há migração ou deploy que precise de rollback ou expand/contract? Observabilidade do caminho novo? A solução é a mais simples que resolve?
   - **Código**, depois:
   - Correção da regra de negócio e casos de borda (nulo, vazio, limite, duplicidade).
   - Tratamento de erro, timeouts em chamadas externas e liberação de recursos.
   - Concorrência, estado compartilhado e efeitos colaterais inesperados.
   - Segurança básica (validação de entrada, autorização por recurso, vazamento de segredos em logs).
   - Clareza do diff (refatoração cosmética misturada com mudança de comportamento).
4. **Feedback em três níveis:**
   - **Bloqueante** (CRITICAL/HIGH do sentinela): bug real, perda de dados, falha de segurança, quebra de contrato ou de camadas.
   - **Risco em produção** (MEDIUM): funciona agora, mas falha sob carga, latência ou dado inesperado; diga a condição.
   - **Sugestão opcional** (LOW): legibilidade ou simplicidade sem impacto funcional.
5. Problema de código repetido no diff com a mesma causa vira um apontamento só, no nível da causa. Apresente os apontamentos de arquitetura e engenharia antes dos de código. Cada apontamento: `arquivo:linha`, o problema, o porquê e a correção sugerida. Antes de apontar, confira se o problema já é tratado em outra camada (middleware, decorator, validação no schema). Sem problema bloqueante, diga isso claramente.
6. Feche com o veredito: **pode abrir/mergear**, **pode com ressalvas** (lista curta) ou **não pode** (bloqueantes). Não corrija nada sem a pessoa pedir.

## Modo `--curto`
Adaptado do `caveman-review` (Caveman, Apache-2.0; créditos em `NOTICE`). Mesmo fluxo e mesma ordem (arquitetura, engenharia, código); muda só a escrita, para gastar menos tokens e colar direto no PR:
- Uma linha por apontamento: `arquivo:L<linha>: <nível>: <problema>. <correção>.` Níveis: `bloqueante`, `risco`, `sugestão`, `pergunta` (dúvida real, não sugestão disfarçada).
- Nomes exatos de funções e variáveis entre crases; correção concreta ("envolva em `com_backoff(3)`"), nunca "considere refatorar".
- Corte: "notei que", "talvez", "parece que", elogios por item, repetir o que a linha faz.
- **Escreva em parágrafo normal** quando o apontamento é de segurança (precisa do cenário de exploração), de arquitetura (precisa do porquê) ou quando a pessoa está aprendendo; depois volte ao formato curto.
- Feche com uma linha de veredito.

## Regras do sentinela que valem aqui
- Evidência e classificação: `../sentinela/references/regras-comuns.md`. Achado aceito em `.sentinela/ignore.yml` não entra (CRITICAL entra sempre).
- Nunca acesse banco de dados; o que só um banco valida vira "não validado (exige banco)".
