# Verificações: Arquiteto de software

Catálogo da área. Aplique os itens que valem para a stack do projeto; os demais contam como "não aplicável". A severidade é o padrão: ajuste com a evidência. Achado cita o id (ex.: `arq-014`). Scripts: `$S/<nome>`. Itens de mudança estrutural alimentam a seção 4 (propostas), não viram correção automática.

| id | tema | sev | verificação | como detectar |
|---|---|---|---|---|
| arq-001 | Camadas | HIGH | Domínio importa framework, ORM, HTTP ou SDK externo | `check-imports.sh` |
| arq-002 | Camadas | HIGH | Ciclo de dependência entre módulos ou pacotes | `check-imports.sh`, `madge --circular`, `pydeps` se instalados |
| arq-003 | Camadas | MEDIUM | Regra de negócio em controller, handler, view ou componente | ler handlers com `if` de regra e cálculos |
| arq-004 | Camadas | MEDIUM | Acesso a dados espalhado (queries fora de repositório/gateway) | grep `session.query`, `prisma.`, `.objects.` fora da camada de dados |
| arq-005 | Camadas | MEDIUM | Entidade de persistência exposta direto na API | modelos ORM serializados em resposta |
| arq-006 | Camadas | MEDIUM | Módulo usa detalhe interno de outro (`_privado`, caminho profundo de import) | grep `from .*\._`, `import .*/internal/` |
| arq-007 | Coesão | MEDIUM | Módulo ou classe deus (muitas responsabilidades, arquivo > 800 linhas) | `wc -l`, contagem de métodos públicos |
| arq-008 | Coesão | LOW | `utils/` ou `common/` virando depósito sem dono | tamanho e variedade de `utils` |
| arq-009 | Coesão | LOW | Pastas por tipo técnico obrigam a tocar 5 lugares para cada feature | `git log --stat` de features recentes |
| arq-010 | Domínio | MEDIUM | Mesmo modelo usado para conceitos diferentes (contextos misturados) | entidades com campos opcionais por "tipo" |
| arq-011 | Domínio | LOW | Lógica de domínio rica implementada em serviços procedurais sobre modelos anêmicos | serviços com regras sobre `getters/setters` |
| arq-012 | Domínio | LOW | Dependência de relógio, aleatoriedade ou ambiente sem abstração (testes difíceis) | `now()`, `random` no domínio |
| arq-013 | Testabilidade | MEDIUM | Dependências instanciadas dentro das classes, sem injeção | `new Cliente(` / `Cliente()` em construtores de serviço |
| arq-014 | Testabilidade | MEDIUM | Efeito colateral na importação do módulo (conexão, leitura de arquivo, rede) | código no nível do módulo |
| arq-015 | Testabilidade | MEDIUM | Singleton global de conexão ou estado | `global`, instância exportada mutável |
| arq-016 | Contrato | MEDIUM | API sem especificação versionada (OpenAPI, GraphQL schema, proto) | procurar `openapi.*`, `schema.graphql`, `*.proto` |
| arq-017 | Contrato | HIGH | Especificação diverge das rotas implementadas | `check-openapi.py` |
| arq-018 | Contrato | HIGH | Mudança incompatível de contrato sem deprecação | `check-openapi-diff.py` |
| arq-019 | Contrato | MEDIUM | Consumidores externos sem estratégia de versionamento | prefixo `/v1`, header de versão, política escrita |
| arq-020 | Contrato | LOW | Paginação, filtros e ordenação inconsistentes entre endpoints | comparar 3 listagens |
| arq-021 | Contrato | LOW | Erros sem formato padrão (ex.: `application/problem+json`) | handlers de erro |
| arq-022 | Contrato | MEDIUM | Eventos e mensagens sem esquema nem versão | produtores de fila/tópico |
| arq-023 | Contrato | LOW | Contratos internos entre módulos sem tipos explícitos (dicts soltos) | assinaturas entre camadas |
| arq-024 | Distribuído | HIGH | Cadeia de chamadas síncronas entre serviços (latência soma, falha em cascata) | clientes HTTP chamando serviços que chamam outros |
| arq-025 | Distribuído | HIGH | Monólito distribuído: serviços com deploy conjunto obrigatório ou banco compartilhado | strings de conexão iguais em serviços diferentes |
| arq-026 | Distribuído | HIGH | Escrita dupla (banco + fila) sem outbox ou garantia de entrega | `commit()` seguido de `publish()` |
| arq-027 | Distribuído | HIGH | Transação de negócio atravessando serviços sem saga/compensação | fluxos multi-serviço com rollback local |
| arq-028 | Distribuído | MEDIUM | Microsserviços sem necessidade (time pequeno, mesmo ciclo de deploy) | número de serviços vs. pessoas e deploys |
| arq-029 | Escala | HIGH | Estado em memória do processo impede mais de uma réplica (sessão, cache, fila local) | dicts globais, `setInterval` com estado |
| arq-030 | Escala | HIGH | Tarefa agendada sem lock roda N vezes com N réplicas | cron/scheduler dentro do app |
| arq-031 | Escala | MEDIUM | Trabalho pesado no caminho síncrono da requisição (deveria ir para fila) | relatórios, e-mails, processamento de mídia em handler |
| arq-032 | Escala | MEDIUM | Operação O(n) por requisição sobre dados que crescem | carregar tabela inteira, filtrar em memória |
| arq-033 | Escala | MEDIUM | Cache sem estratégia de invalidação definida | `cache.set` sem `delete`/TTL coerente |
| arq-034 | Escala | MEDIUM | Payload e upload sem limite definido na arquitetura | config do servidor e do proxy |
| arq-035 | Resiliência | HIGH | Ponto único de falha (instância única, dependência sem fallback) | manifests, compose, réplicas |
| arq-036 | Resiliência | MEDIUM | Sem id de correlação atravessando serviços e filas | propagação de `traceparent`/`X-Request-Id` |
| arq-037 | Segurança | CRITICAL | Isolamento de tenant não garantido num ponto central (cada query lembra o filtro) | grep `tenant_id` em queries soltas |
| arq-038 | Segurança | HIGH | Autorização espalhada em vez de política central | checagens de papel duplicadas em handlers |
| arq-039 | Segurança | HIGH | Dados sensíveis sem classificação nem decisão de criptografia em repouso | modelos com documento, saúde, cartão |
| arq-040 | Dados | HIGH | Mudança de esquema sem expand/contract (quebra a versão anterior no deploy) | migrações que renomeiam/apagam coluna |
| arq-041 | Dados | MEDIUM | Mais de um serviço escreve na mesma tabela | grep da tabela em repositórios diferentes |
| arq-042 | Configuração | MEDIUM | Valores por ambiente fixos no código | URLs, hosts, chaves de ambiente em literais |
| arq-043 | Integração | MEDIUM | SDK externo usado direto por todo o código, sem adaptador | imports do SDK fora de `infra/adapters` |
| arq-044 | Integração | LOW | Dependência de fornecedor no núcleo sem necessidade | tipos do fornecedor no domínio |
| arq-045 | Integração | MEDIUM | Recurso caro (LLM, API paga) acionado por requisição sem limite ou cache | chamadas a APIs pagas em handlers |
| arq-046 | Simplicidade | LOW | Interfaces, fábricas e camadas especulativas sem segunda implementação | skill `anti-overengineering` |
| arq-047 | Simplicidade | LOW | Duas soluções para o mesmo problema (dois ORMs, dois brokers) | manifestos de dependência |
| arq-048 | Monorepo | MEDIUM | Pacote importa outro sem declarar a dependência | `package.json`/`pyproject` vs imports |
| arq-049 | Decisões | LOW | Decisões estruturais sem registro (ADR) | `docs/adr`, `docs/decisions` |
| arq-050 | Decisões | LOW | Documentação ou diagrama de arquitetura desatualizado | comparar com a estrutura real |
