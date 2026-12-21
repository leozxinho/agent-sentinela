---
name: sentinela
description: Atalho para o agente sentinela. Primeiro o usuário escolhe as áreas (Engenheiro de software, Arquiteto, Backend, Frontend, UI/UX, QA, DevOps; uma ou várias) e o sentinela usa só as etapas, skills e ferramentas delas. Sem flag faz auditoria completa (relatório com nota e evolução). --diff [base] audita só as mudanças da branch. --fix aplica correções CRITICAL/HIGH após a auditoria. --dev cria uma feature pelo pipeline com gates e aprovações do usuário.
argument-hint: "[--papeis=backend,qa | --todos] [--diff [base] | --fix | --dev <feature> | caminho]"
disable-model-invocation: true
---

Pedido: $ARGUMENTS

Pasta de scripts do sentinela: `scripts/` dentro do diretório base desta skill (informado ao carregá-la). Chame de `$S`. Regras comuns: `references/regras-comuns.md` no mesmo diretório.

## 1. Escolha das áreas (sempre, antes de qualquer modo)
1. Se o pedido tiver `--papeis=<ids>` ou `--todos`, use isso e vá para o passo 4.
2. Senão, mostre o seletor: rode `python3 $S/papeis.py menu` e chame a ferramenta **AskUserQuestion** com exatamente as perguntas que ele devolve (duas perguntas na mesma tela, seleção múltipla: "Engenharia" e "Produto/Ops"). Não acrescente nem renomeie opções.
   - Sem a ferramenta AskUserQuestion: mostre a saída de `python3 $S/papeis.py lista` e espere a resposta.
   - Sem usuário para responder (ex.: `claude -p` em CI, pergunta recusada): use `python3 $S/papeis.py salvo`; se vier vazio, `todos`. Diga qual seleção foi usada.
3. Junte os rótulos marcados nas duas perguntas, separados por vírgula. "Todas as áreas" = `todos`. Texto livre em "Outro": passe como está. Nada marcado nas duas: pergunte de novo uma vez; de novo nada, use `todos`.
4. Resolva e grave: `python3 $S/papeis.py resolver "<seleção>"` (se recusar, mostre o erro e pergunte de novo) e `python3 $S/papeis.py salvar "<seleção>"`.
5. Mostre uma linha: `Áreas: <rótulos> · etapas <números> · skills: <lista curta>`. Os ids resolvidos (campo `papeis`) são a `<seleção>` dos próximos passos.

## 2. Se o pedido contém `--dev`
O pipeline exige aprovações do usuário no meio (escopo, spec, contrato), então rode **nesta conversa**, não em subagente:
1. Leia o agente: `.claude/agents/sentinela.md` do projeto, `~/.claude/agents/sentinela.md` ou `$S/../../../agents/sentinela.md` (instalação como plugin). Siga a seção Preparação e as regras obrigatórias dele, usando o `$S` acima.
2. Carregue a skill `dev-pipeline` (como plugin: `sentinela:dev-pipeline`) e execute-a com a feature descrita no pedido e a linha `Papéis: <ids>`.

## 3. Caso contrário (auditoria completa, `--diff` ou `--fix`)
Delegue ao subagente `sentinela` (ferramenta Agent; como plugin o tipo é `sentinela:sentinela`). No prompt, passe o pedido como está (vazio = auditoria completa, sem as flags de papéis), a linha `Pasta de scripts: <caminho absoluto de $S>` e a linha `Papéis: <ids resolvidos, separados por vírgula>`.
Ao receber o resultado, mostre o relatório ao usuário sem resumir as tabelas e repita a pergunta final sobre qual proposta de arquitetura seguir (se houver).
Se o subagente terminou com erro, rode `python3 $S/estado.py encerrar --sem-relatorio "<erro>"` e mostre o erro ao usuário.
