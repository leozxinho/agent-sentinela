# Verificações: QA

Catálogo da área. Aplique os itens que valem para o projeto; os demais contam como "não aplicável". A severidade é o padrão: ajuste com a evidência. Achado cita o id (ex.: `qa-004`). Scripts: `$S/<nome>`. Testes nunca usam banco real: fakes, mocks ou in-memory.

| id | tema | sev | verificação | como detectar |
|---|---|---|---|---|
| qa-001 | Rastreabilidade | HIGH | Requisito ou critério de aceite sem teste correspondente | `check-trace.py` |
| qa-002 | Rastreabilidade | HIGH | Arquivo alterado na branch sem teste que o exercite | `changed-files.sh` + testes |
| qa-003 | Rastreabilidade | MEDIUM | Bug corrigido sem teste de regressão | `git log --grep fix` |
| qa-004 | Força | HIGH | Teste sem assert, com `assert True` ou que só verifica que não lançou erro | grep testes sem `assert`/`expect` |
| qa-005 | Força | HIGH | Teste verifica o mock, não o comportamento | asserts apenas em `called_with` do próprio sujeito |
| qa-006 | Força | MEDIUM | Assert fraco (`is not None`, `len > 0`) onde cabe valor exato | leitura dos asserts |
| qa-007 | Força | LOW | Snapshot gigante que ninguém revisa | arquivos `.snap` grandes |
| qa-008 | Cobertura | HIGH | Ramos de erro sem teste (exceções, retornos de falha) | cobertura de ramos |
| qa-009 | Cobertura | MEDIUM | Bordas sem teste (0, 1, máximo, vazio, nulo, unicode) | parametrizações |
| qa-010 | Cobertura | MEDIUM | Validação sem casos negativos | testes de entrada inválida |
| qa-011 | Cobertura | HIGH | Rotas sem testes de 401/403 | skill `api-route-tester` |
| qa-012 | Cobertura | MEDIUM | Paginação sem teste nas bordas (última página, página vazia, limite máximo) | testes de listagem |
| qa-013 | Cobertura | MEDIUM | Upload sem teste de tipo inválido e tamanho excedido | testes de upload |
| qa-014 | Cobertura | MEDIUM | Falha de dependência (timeout, 503, conexão recusada) não simulada | mocks de cliente HTTP |
| qa-015 | Cobertura | HIGH | Operação repetível sem teste de idempotência | webhooks e jobs |
| qa-016 | Cobertura | MEDIUM | Concorrência sem teste (duas requisições iguais ao mesmo tempo) | testes de corrida |
| qa-017 | Cobertura | MEDIUM | Feature flag testada só num estado | testes com flag ligada e desligada |
| qa-018 | Cobertura | LOW | Parser ou função pura sem teste baseado em propriedades | `hypothesis`, `fast-check` se usados |
| qa-019 | Cobertura | MEDIUM | Código novo do diff abaixo da cobertura do restante | cobertura do diff (`diff-cover`) se disponível |
| qa-020 | Estabilidade | MEDIUM | Teste instável por `sleep`, relógio real ou espera fixa | grep `sleep(`, `setTimeout` em testes |
| qa-021 | Estabilidade | MEDIUM | Teste depende da ordem de execução | rodar com ordem aleatória (`pytest -p randomly`) se disponível |
| qa-022 | Estabilidade | HIGH | Teste usa rede ou serviço externo real | URLs reais em testes |
| qa-023 | Estabilidade | HIGH | Teste usa banco real (regra do sentinela) | strings de conexão em fixtures |
| qa-024 | Estabilidade | MEDIUM | Dados aleatórios sem semente | `random`, `faker` sem seed |
| qa-025 | Estabilidade | LOW | Fuso, locale ou relógio não fixados nos testes | `TZ`, `freezegun`, fake timers |
| qa-026 | Estabilidade | MEDIUM | Fixture compartilhada mutável entre testes | fixtures de escopo de módulo modificadas |
| qa-027 | Estabilidade | LOW | Testes deixam arquivos temporários | `tmp_path`/limpeza |
| qa-028 | Estabilidade | MEDIUM | Testes não isolados para rodar em paralelo | estado global, portas fixas |
| qa-029 | Higiene | MEDIUM | Testes pulados (`skip`, `xfail`, `.only`, `xit`) sem motivo | grep |
| qa-030 | Higiene | LOW | Nome do teste não descreve o comportamento esperado | nomes `test_1`, `it('works')` |
| qa-031 | Higiene | LOW | Estrutura sem preparar/agir/verificar clara | testes longos misturados |
| qa-032 | Higiene | LOW | Testes duplicados ou redundantes | casos iguais em arquivos diferentes |
| qa-033 | Higiene | MEDIUM | Dados de teste com dados pessoais reais | fixtures com nomes/documentos reais |
| qa-034 | Pirâmide | LOW | Excesso de ponta a ponta e poucos testes de unidade | contagem por tipo |
| qa-035 | Pirâmide | MEDIUM | Teste de unidade lento (> 1 s) | `pytest --durations`, relatórios do runner |
| qa-036 | Contrato | MEDIUM | Respostas de API sem validação contra o esquema nos testes | `schemathesis`, validação de JSON Schema |
| qa-037 | Contrato | MEDIUM | Sem teste de contrato entre consumidor e provedor quando há vários serviços | Pact ou equivalente |
| qa-038 | Contrato | MEDIUM | Mensagens/eventos da versão anterior não testados (compatibilidade) | testes de desserialização |
| qa-039 | Interface | MEDIUM | Estados de carregando, vazio e erro sem teste de componente | Testing Library |
| qa-040 | Interface | LOW | Sem verificação automática de acessibilidade em componentes | `jest-axe`, `@axe-core/playwright` |
| qa-041 | Interface | LOW | Caminho principal sem teste ponta a ponta | Playwright/Cypress |
| qa-042 | Interface | LOW | Traduções não verificadas | `check-i18n.py` |
| qa-043 | Segurança | MEDIUM | Campos sem teste com entradas maliciosas (injeção, tamanhos extremos) | testes de validação |
| qa-044 | Performance | LOW | Operação crítica sem teste de tempo máximo | smoke de performance |
| qa-045 | Processo | HIGH | Testes não rodam no CI em todo PR | workflows |
| qa-046 | Processo | HIGH | Teste falhando não bloqueia o merge | `continue-on-error`, `\|\| true` no CI |
| qa-047 | Processo | MEDIUM | Cobertura não medida ou sem mínimo no CI | `--cov-fail-under`, `coverageThreshold` |
| qa-048 | Processo | LOW | Ambiente de teste não reproduzível (versões soltas) | lockfiles, versões de runtime |
| qa-049 | Processo | LOW | Bug relatado sem passos de reprodução virando teste | issues/PRs de correção |
| qa-050 | Processo | LOW | Mutação não avaliada em módulo crítico (testes passam com o código errado) | `mutmut`/Stryker se instalados |
