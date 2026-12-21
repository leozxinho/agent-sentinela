---
name: token-efficiency
user-invocable: false
description: Audita e reduz o consumo de tokens de prompts, skills, agentes, CLAUDE.md e sessões (contexto, chamadas de ferramentas, execução e saída) sem perder qualidade, segurança ou verificações. Use para otimizar prompts/skills/agentes ou analisar por que uma sessão consumiu muito.
argument-hint: "[arquivo(s) de prompt/skill/agente, pasta ou 'sessao'] [--fix]"
---

# Token Efficiency Auditor

Alvo: $ARGUMENTS. Se vazio, audite `CLAUDE.md`, `.claude/skills/`, `.claude/agents/` do projeto e `~/.claude/skills/`, `~/.claude/agents/`, `~/.claude/CLAUDE.md`.

## Objetivo
Produzir resultados iguais ou melhores com menor consumo. Menos texto não é a meta; menos desperdício é.

**Regra fundamental:** nunca usar mais contexto, ferramentas, chamadas ou tokens do que o necessário; nunca remover verificações de segurança, validações, testes ou informações necessárias para a qualidade do resultado.

## Quando usar
- Prompts, skills, agentes ou CLAUDE.md longos, repetitivos ou carregados com frequência.
- Sessões que estouram limite de uso, compactam cedo ou ficam lentas.
- Antes de distribuir skills/agentes para o time.

## Quando NÃO usar
- Para auditar o código da aplicação (use as outras skills).
- Para encurtar respostas que precisam de detalhe técnico, riscos ou justificativas.

## Onde o consumo acontece (priorize nesta ordem)
1. **Contexto carregado sempre**: CLAUDE.md (todos os níveis), regras, descrições de skills, skills pré-carregadas em agentes (`skills:` no frontmatter), servidores MCP com muitas ferramentas. Custo recorrente em toda sessão/execução.
2. **Leitura de arquivos e saídas de ferramentas**: arquivos inteiros, logs longos, buscas amplas, testes verbosos.
3. **Repetição**: releitura de arquivos, comandos reexecutados, investigação refeita, tentativas sem progresso.
4. **Subagentes**: cada um começa do zero e reconstrói contexto.
5. **Saída**: respostas, relatórios intermediários, código repetido.

## Metodologia

### Etapa 1: Contextualização
- Liste o que é carregado em toda sessão (CLAUDE.md, skills, agentes, MCP) e o tamanho de cada arquivo:
  `wc -c CLAUDE.md ~/.claude/CLAUDE.md .claude/skills/*/SKILL.md ~/.claude/skills/*/SKILL.md ~/.claude/agents/*.md 2>/dev/null`
- Estimativa: ~4 caracteres por token em inglês, ~3,5 em português. Rotule como **estimado**.

### Etapa 2: Investigação

**Prompts, skills e agentes**
- [ ] Instruções duplicadas (dentro do arquivo ou entre arquivos, ex.: regras repetidas em todas as skills e no agente).
- [ ] Contextualização excessiva ou papel/persona longo sem efeito no comportamento.
- [ ] Informações já presentes no contexto (CLAUDE.md, README) repetidas.
- [ ] Regras redundantes ou que o modelo já segue por padrão.
- [ ] Instruções ambíguas (geram idas e vindas, que custam mais que a instrução clara).
- [ ] Exemplos longos onde um curto bastaria; exemplos duplicados.
- [ ] `description` de skill longa demais (é carregada sempre para decidir quando usar).
- [ ] Agente pré-carregando skills que nem sempre se aplicam (prefira ler o SKILL.md sob demanda).
- [ ] Conteúdo raramente usado que poderia ir para arquivo de referência lido só quando necessário.

**Comportamento de sessão** (quando houver transcrição ou relato)
- [ ] Leitura integral de arquivos grandes sem necessidade (use busca por símbolo e leitura por trecho).
- [ ] Releitura de arquivos não alterados; comandos reexecutados sem mudança.
- [ ] Ferramentas independentes chamadas em sequência em vez de em paralelo.
- [ ] Pesquisa na web para algo já disponível no projeto ou no contexto.
- [ ] Subagentes para tarefas simples.
- [ ] Retentativas sem limite e sem mudança de abordagem.
- [ ] Saídas de teste/log completas quando só as falhas importam (`pytest -q`, `go test ./... 2>&1 | tail -50`).
- [ ] Relatórios intermediários e narração desnecessária.

### Etapa 3: Validação
- Toda versão compacta proposta deve preservar: objetivo, regras de segurança, critérios de aprovação, formato de saída e casos de borda. Compare original × proposta item por item.
- Métricas reais somente quando a plataforma fornecer (ex.: `/context`, `/cost`, `/usage` no Claude Code, métricas de `usage` da API: input, output, cache read/write). Nunca invente números; sem acesso, declare a análise como **qualitativa/estimada**.

### Etapa 4: Relatório

## Formato do relatório
1. **Mapa de consumo**: tabela `fonte | carregado quando | tamanho (estimado ou medido) | frequência`.
2. **Desperdícios**: `[ALTO/MÉDIO/BAIXO] | arquivo/fonte | desperdício | evidência | proposta | economia estimada | risco de perda de qualidade`.
3. **Versões compactas** (só onde a economia for real): antes → depois, destacando o que foi removido e por que não faz falta.
4. **Hábitos de sessão** recomendados (curtos).
5. **Conclusão**: medido vs estimado, impacto esperado, perdas de qualidade possíveis.

## Aplicar (somente com --fix)
- Faça backup ou exija git limpo antes de editar.
- Edite apenas o que foi aprovado no relatório; nunca remova regras de segurança, validação ou testes.
- Mostre o tamanho antes e depois de cada arquivo.

## Evitando falsos positivos
- Repetição intencional em arquivos independentes (cada skill precisa funcionar sozinha) pode ser necessária; aponte, mas não remova sem considerar o uso isolado.
- Instrução "óbvia" que corrige um comportamento observado do modelo não é redundante.
- Contexto extenso pode ser o mínimo necessário para tarefas complexas; avalie pelo efeito no resultado, não pelo tamanho.
