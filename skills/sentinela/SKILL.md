---
name: sentinela
description: Atalho para o agente sentinela. Sem flag faz auditoria completa do projeto (relatório com nota e evolução). --diff [base] audita só as mudanças da branch. --fix aplica correções CRITICAL/HIGH após a auditoria. --dev cria uma feature pelo pipeline com gates e aprovações do usuário.
argument-hint: "[--diff [base] | --fix | --dev <feature> | caminho]"
disable-model-invocation: true
---

Pedido: $ARGUMENTS

Pasta de scripts do sentinela: `scripts/` dentro do diretório base desta skill (informado ao carregá-la). Chame de `$S`. Regras comuns: `references/regras-comuns.md` no mesmo diretório.

## Se o pedido contém `--dev`
O pipeline exige aprovações do usuário no meio (escopo, spec, contrato), então rode **nesta conversa**, não em subagente:
1. Leia o agente: `.claude/agents/sentinela.md` do projeto, `~/.claude/agents/sentinela.md` ou `$S/../../../agents/sentinela.md` (instalação como plugin). Siga a seção Preparação e as regras obrigatórias dele, usando o `$S` acima.
2. Carregue a skill `dev-pipeline` (como plugin: `sentinela:dev-pipeline`) e execute-a com a feature descrita no pedido.

## Caso contrário (auditoria completa, `--diff` ou `--fix`)
Delegue ao subagente `sentinela` (ferramenta Agent; como plugin o tipo é `sentinela:sentinela`). No prompt, passe o pedido como está (vazio = auditoria completa) e a linha `Pasta de scripts: <caminho absoluto de $S>`.
Ao receber o resultado, mostre o relatório ao usuário sem resumir as tabelas e repita a pergunta final sobre qual proposta de arquitetura seguir.
Se o subagente terminou com erro, rode `rm -f .sentinela/ativo`.
