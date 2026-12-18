# Verificações: Desenvolvedor backend

Catálogo da área. Aplique os itens que valem para a stack do projeto; os demais contam como "não aplicável". A severidade é o padrão: ajuste com a evidência. Achado cita o id (ex.: `back-007`). Scripts: `$S/<nome>`. Nunca acesse banco: índices e migrações se avaliam lendo os arquivos.

| id | tema | sev | verificação | como detectar |
|---|---|---|---|---|
| back-001 | Autenticação | CRITICAL | Rota que mexe em dado de usuário sem autenticação | listar rotas e decorators/middlewares de auth |
| back-002 | Autorização | CRITICAL | IDOR: recurso buscado por id sem checar dono ou tenant | `get(id)` seguido de resposta sem comparar `user_id/tenant_id` |
| back-003 | Autorização | CRITICAL | Papel verificado só na interface, não no servidor | rotas administrativas sem checagem de papel |
| back-004 | Autenticação | CRITICAL | JWT sem verificar assinatura, `exp`, `aud` ou aceitando `alg: none`; segredo fraco | config da lib de JWT |
| back-005 | Autenticação | CRITICAL | Senha com hash fraco (`md5`, `sha1`, `sha256` puro) | grep `hashlib.md5`, `sha1(`, `createHash('md5')` |
| back-006 | Autenticação | HIGH | Recuperação de senha sem token de uso único com expiração | fluxo de reset |
| back-007 | Autenticação | MEDIUM | Login e recuperação revelam se o usuário existe | mensagens diferentes para usuário inexistente |
| back-008 | Autenticação | HIGH | Sem limite de tentativas em login, OTP e endpoints caros | middleware de rate limit |
| back-009 | Entrada | HIGH | Corpo e parâmetros sem validação de esquema (tipo, tamanho, enum, formato) | handlers sem Pydantic/Zod/Joi/validator |
| back-010 | Entrada | HIGH | Mass assignment: corpo da requisição aplicado direto ao modelo | `Model(**body)`, `Object.assign(model, req.body)` |
| back-011 | Entrada | MEDIUM | Sem tamanho máximo de corpo/JSON | config do servidor (`client_max_body_size`, `bodyParser.limit`) |
| back-012 | Entrada | HIGH | Regex aplicada a entrada com backtracking catastrófico (ReDoS) | regex com `(a+)+`, `(.*)*` |
| back-013 | Injeção | CRITICAL | SQL ou query montada com interpolação | grep `f"SELECT`, `.raw(`, `execute(.*%` |
| back-014 | Injeção | CRITICAL | Desserialização insegura (`pickle`, `yaml.load` sem SafeLoader, `eval`) | grep |
| back-015 | Injeção | CRITICAL | SSRF: servidor busca URL vinda do usuário sem lista de permitidos | `requests.get(url)` com parâmetro externo |
| back-016 | Injeção | HIGH | Comando de sistema com entrada externa | `subprocess` com `shell=True`, `exec(` |
| back-017 | Upload | HIGH | Upload sem validar tipo real, tamanho e nome; salvo em pasta servida | handlers de upload |
| back-018 | Web | HIGH | CORS `*` junto com credenciais, ou origem refletida | config de CORS |
| back-019 | Web | MEDIUM | Cookie de sessão sem `HttpOnly`, `Secure`, `SameSite` | `set_cookie`, `res.cookie` |
| back-020 | Web | HIGH | Sessão por cookie sem proteção CSRF | rotas POST/PUT com sessão por cookie |
| back-021 | Web | MEDIUM | Dado sensível em query string (fica em logs e proxies) | `?token=`, `?password=` |
| back-022 | Erros | HIGH | Resposta de erro expõe stack, SQL ou caminho interno | handlers de exceção, modo debug ligado |
| back-023 | Erros | MEDIUM | Status HTTP errado (200 com erro, 500 para validação, 404 vs 403) | testes e handlers |
| back-024 | Dados | HIGH | N+1: consulta por item em laço de listagem | ORM lazy load dentro de `for` |
| back-025 | Dados | HIGH | Listagem sem paginação ou sem limite máximo | rotas de lista sem `limit` |
| back-026 | Dados | MEDIUM | Filtro ou ordenação em coluna sem índice nas migrações | migrações vs `where/order_by` frequentes |
| back-027 | Dados | HIGH | Operação de vários passos sem transação | várias escritas sem `transaction/atomic` |
| back-028 | Dados | MEDIUM | Transação aberta durante chamada externa | HTTP dentro de bloco transacional |
| back-029 | Dados | MEDIUM | Paginação por offset instável ou sem ordenação determinística | `order_by` ausente ou não único |
| back-030 | Dados | MEDIUM | Registros com exclusão lógica aparecem em listagens | `deleted_at` sem filtro padrão |
| back-031 | Dados | MEDIUM | Atualização concorrente sobrescreve dados (sem ETag/versão/`If-Match`) | PUT/PATCH sem controle de concorrência |
| back-032 | Dados | MEDIUM | Datas e decimais serializados de forma inconsistente (sem ISO 8601/UTC, decimal como float) | serializers |
| back-033 | Resiliência | HIGH | Cliente HTTP, driver ou fila sem timeout | config dos clientes |
| back-034 | Resiliência | MEDIUM | Retry sem backoff, sem limite ou em erro não transitório | wrappers de retry |
| back-035 | Resiliência | HIGH | Criação/pagamento sem chave de idempotência | POST críticos |
| back-036 | Resiliência | HIGH | Webhook recebido sem verificar assinatura | handlers de webhook |
| back-037 | Resiliência | MEDIUM | Worker sem retry limitado nem fila de mensagens mortas | config do Celery/BullMQ/Sidekiq |
| back-038 | Performance | HIGH | Trabalho CPU ou I/O síncrono bloqueando o event loop | código síncrono em handlers async |
| back-039 | Performance | MEDIUM | Conexão nova por requisição, sem pool | criação de cliente dentro do handler |
| back-040 | Performance | HIGH | Cache sem TTL ou com chave sem usuário/tenant (vaza dados) | `cache.set(` |
| back-041 | Operação | MEDIUM | Logs sem estrutura nem id de requisição | config de logging |
| back-042 | Operação | MEDIUM | Sem `liveness`/`readiness` ou readiness que não checa dependências | rotas `/health` |
| back-043 | Operação | MEDIUM | Sem graceful shutdown (requisições cortadas no deploy) | tratamento de `SIGTERM` |
| back-044 | Operação | LOW | Configuração não validada na inicialização | leitura de env sem esquema |
| back-045 | Operação | MEDIUM | Agendamento ignora fuso horário | cron e cálculos de data |
| back-046 | Contrato | HIGH | Implementação diverge do OpenAPI | `check-openapi.py` |
| back-047 | Contrato | HIGH | Mudança incompatível no contrato | `check-openapi-diff.py` |
| back-048 | Contrato | LOW | Endpoint descontinuado sem `Deprecation`/`Sunset` | rotas antigas |
| back-049 | Testes | HIGH | Rotas sem testes de 401, 403, 404 e 422 | skill `api-route-tester` |
| back-050 | Testes | MEDIUM | Testes dependem de banco real em vez de fakes | fixtures com conexão real (regra do sentinela) |
