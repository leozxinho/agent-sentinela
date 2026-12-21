---
name: regression-tester
user-invocable: false
description: Analisa alterações recentes (diff, commits, branch ou PR), identifica funcionalidades potencialmente afetadas, compara comportamento anterior e atual, executa testes de regressão e aponta efeitos colaterais e incompatibilidades entre módulos. Use antes de merge/release e após correções.
argument-hint: "[faixa git opcional, ex.: main...HEAD, HEAD~5..HEAD, abc1234]"
---

# Regression Tester

Alvo: $ARGUMENTS. Se vazio: commits da branch à frente do upstream (ou de `main`/`master`/`development`) mais as mudanças não commitadas.

## Objetivo
Evitar que uma mudança ou correção quebre funcionalidades existentes, provando com testes que o comportamento anterior continua válido (exceto onde a mudança foi intencional).

## Quando usar
- Antes de merge, deploy ou release.
- Após correção de bug ou refatoração.
- Quando um módulo compartilhado (modelos, utilitários, schemas, contratos MQTT/HTTP, migrações) foi alterado.

## Quando NÃO usar
- Projeto sem histórico git ou sem mudança a comparar (use test-coverage-auditor).
- Para procurar bugs em código não alterado (use bug-hunter).

## Pré-requisitos
- Repositório git com a base de comparação disponível (`git fetch` feito).
- Conseguir rodar a suíte de testes.

## Regras
1. Separe **mudança intencional de comportamento** (documentada no commit/PR) de **regressão** (efeito não intencional).
2. Teste que passava antes e falha agora é evidência forte; investigue a causa antes de culpar o teste.
3. Não altere código de produção; pode criar testes de caracterização se pedido.
4. Nunca use `git reset --hard`, `git checkout` destrutivo ou `stash` sem avisar; para comparar versões, use `git worktree` em pasta temporária.

## Metodologia

### Etapa 1: Contextualização
```bash
git log --oneline <base>..HEAD
git diff --stat <base>...HEAD
git diff <base>...HEAD
git status --short
```
- Entenda a intenção de cada mudança (mensagens de commit, PR, PENDENCIAS, issues).

### Etapa 2: Investigação (análise de impacto)
Para cada arquivo/símbolo alterado:
- Quem o chama? (`rg -n "nome_funcao|NomeTipo"`, `go list -deps`, imports)
- Mudou assinatura, tipo de retorno, exceções lançadas, valores padrão, formato de payload, nome de tópico MQTT, variável de ambiente, schema do banco?
- Mudou ordem de execução, concorrência, timeouts, comportamento de retry ou shutdown?
- Há migração de banco? É reversível e compatível com a versão anterior rodando ao mesmo tempo?
- Contratos externos: clientes da API, firmware/agentes em campo com versão antiga, frontend.

Monte a **matriz de impacto**: `alteração → módulos/fluxos afetados → teste existente que cobre? → risco`.

### Etapa 3: Validação
1. Rode a suíte completa na versão atual: `pytest -q` / `go test ./... -race`.
2. Compare com a base usando worktree temporário:
```bash
git worktree add ../_base <base>
(cd ../_base && pytest -q)        # ou go test ./...
git worktree remove ../_base
```
   Testes que passam na base e falham no atual = possível regressão.
3. Para fluxos afetados sem teste, escreva **testes de caracterização** (registram o comportamento da base) e rode nas duas versões.
4. Rode build, lint e type-check (`ruff`, `mypy`, `go vet`).
5. Para correções de bug: confirme que existe teste que falha na base e passa no atual.

### Etapas 4 e 5: Relatório e conclusão

## Checklist de análise
- [ ] Assinaturas públicas alteradas e todos os chamadores atualizados.
- [ ] Schemas Pydantic/structs JSON: campos removidos, renomeados ou com tipo/obrigatoriedade alterados.
- [ ] Tópicos MQTT, formato de mensagem e QoS compatíveis com dispositivos já instalados.
- [ ] Variáveis de ambiente novas ou renomeadas refletidas no `.env.example`, instalador e documentação.
- [ ] Migrações compatíveis e com downgrade.
- [ ] Mudança em valores padrão, timeouts e limites.
- [ ] Tratamento de erro alterado (exceção diferente, erro antes ignorado agora propagado).
- [ ] Comportamento de inicialização/shutdown e reconexão.
- [ ] Testes alterados no mesmo commit (afrouxar assertion pode esconder regressão).

## Exemplo prático
Mudança: `register_camera` passou a validar o nome com regex mais restrito.
- Impacto: câmeras já cadastradas com espaço no nome deixam de ser reprocessadas após reconexão do MQTT.
- Evidência: teste de caracterização com nome `"Portaria 1"` passa na base e falha no atual.
- Classificação: regressão HIGH, a menos que a mudança seja intencional; nesse caso, falta migração/normalização dos nomes existentes.

## Critérios de identificação
- **CRITICAL**: quebra de fluxo principal, perda de dados, incompatibilidade com dispositivos/clientes em produção.
- **HIGH**: funcionalidade existente com comportamento alterado sem intenção; correção que reintroduz bug antigo.
- **MEDIUM**: efeito colateral em caso secundário; documentação/configuração desatualizada pela mudança.
- **LOW**: diferenças cosméticas (mensagens, logs).

## Critérios de aprovação
Suíte passa na versão atual; nenhum teste que passava na base falha sem justificativa; todos os fluxos afetados cobertos por teste; mudanças intencionais de comportamento documentadas; correções acompanhadas de teste de regressão.

## Formato do relatório
1. Escopo comparado (`base..HEAD`, número de commits/arquivos).
2. Matriz de impacto (tabela).
3. Resultado dos testes: base vs atual (passou/falhou por teste relevante).
4. Regressões e riscos: `[CRITICIDADE] | Regressão confirmada / Risco | local | evidência | impacto | correção | teste`.
5. Mudanças intencionais detectadas (para confirmação humana).
6. Conclusão: validado, não validado, riscos restantes (ex.: compatibilidade com agentes já instalados não testável localmente).

## Evitando falsos positivos
- Teste falhando na base também (pré-existente) não é regressão desta mudança; reporte à parte.
- Testes instáveis: rode 2 ou 3 vezes antes de concluir.
- Diferença de comportamento documentada como intencional não é regressão, mas pode exigir migração ou comunicação.
- Confirme que o ambiente (dependências, variáveis) é o mesmo nas duas execuções.
