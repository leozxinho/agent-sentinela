# Verificações: Engenheiro de software

Catálogo da área. Aplique os itens que valem para a stack do projeto; os demais contam como "não aplicável". A severidade é o padrão: ajuste com a evidência (alcance, exposição, dado envolvido). Achado cita o id (ex.: `eng-012`). Scripts: `$S/<nome>`.

| id | tema | sev | verificação | como detectar |
|---|---|---|---|---|
| eng-001 | Erros | HIGH | Erro engolido: `except: pass`, `catch {}` ou só log, e o fluxo segue como se tivesse dado certo | grep `except.*:\s*pass`, `catch\s*\([^)]*\)\s*\{\s*\}`, `.catch(() => {})` |
| eng-002 | Erros | MEDIUM | Captura genérica (`Exception`, `Throwable`, `catch (e)`) esconde erro de programação | grep `except Exception`, `except BaseException`, `catch (Throwable` |
| eng-003 | Erros | HIGH | Erro interno (stack trace, SQL, caminho) devolvido ao cliente | handlers de erro, `str(e)` / `err.message` em resposta |
| eng-004 | Erros | LOW | Estratégia de erro inconsistente entre módulos (exceções num, códigos de retorno noutro) | comparar 3 módulos de serviço |
| eng-005 | Recursos | MEDIUM | Arquivo, conexão, cursor ou lock sem fechamento garantido (`with`, `try/finally`, `defer`, `using`) | `open(` fora de `with`, `connect(` sem `close` |
| eng-006 | Corretude | HIGH | Argumento padrão mutável (`def f(x=[])`, `={}`) | ruff B006 / grep `=\[\]\)`, `=\{\}\)` |
| eng-007 | Corretude | HIGH | Retorno possivelmente vazio usado sem checagem (`find`, `get`, `first`, `dict.get`, `?.` faltando) | ler chamadas cujo retorno pode ser `None/null/undefined` |
| eng-008 | Corretude | MEDIUM | Off-by-one em paginação, `range`, `slice`, limites inclusivos/exclusivos | ler laços e cálculos de `offset/limit` |
| eng-009 | Corretude | MEDIUM | Data sem fuso (`datetime.now()`, `new Date()` local) comparada ou gravada como UTC | grep `datetime.now()`, `utcnow`, `new Date(` |
| eng-010 | Corretude | HIGH | Dinheiro em `float`/`double` | grep `price`, `amount`, `valor` com `float`/`Number` |
| eng-011 | Corretude | LOW | Comparação de ponto flutuante com `==` | grep `== 0.`, `== .*\.\d` |
| eng-012 | Concorrência | HIGH | Estado global mutável compartilhado entre requisições ou threads | variáveis de módulo modificadas em handler |
| eng-013 | Concorrência | HIGH | Verifica-depois-age (`if not exists: create`) sem lock, constraint única ou upsert | ler criação de recurso único |
| eng-014 | Concorrência | HIGH | Chamada bloqueante dentro de função `async` (`requests`, `time.sleep`, I/O síncrono) | grep dentro de `async def` |
| eng-015 | Concorrência | HIGH | Promise sem `await`/`.catch` (erro some, ordem quebra) | eslint `no-floating-promises` ou leitura |
| eng-016 | Concorrência | MEDIUM | Laço de retry ou polling sem limite | grep `while True`, `while (true)`, `retry` |
| eng-017 | Segurança | HIGH | Entrada externa sem validação de esquema na borda (tipo, tamanho, enum) | handlers, CLIs, consumidores de fila |
| eng-018 | Segurança | CRITICAL | SQL, shell ou template montado por concatenação com entrada externa | grep `f"SELECT`, `+ " WHERE`, `shell=True`, `exec(` |
| eng-019 | Segurança | CRITICAL | Segredo no código ou versionado | `check-secrets.py` |
| eng-020 | Segurança | HIGH | Log com senha, token, documento ou dado pessoal | grep `log.*(password\|token\|cpf\|authorization)` |
| eng-021 | Segurança | HIGH | Caminho de arquivo montado com entrada do usuário (path traversal) | `open(`/`join(` com parâmetro de requisição |
| eng-022 | Segurança | MEDIUM | Segredo comparado com `==` (não constante no tempo) | trocar por `hmac.compare_digest`/`timingSafeEqual` |
| eng-023 | Resiliência | HIGH | Chamada externa (HTTP, fila, subprocesso) sem timeout | grep `requests.`, `fetch(`, `http.Client{` sem timeout |
| eng-024 | Resiliência | HIGH | Operação repetível (webhook, job, consumidor) sem idempotência | ler handlers de webhook e workers |
| eng-025 | Contrato | HIGH | Mudança em contrato público sem checar consumidores | `check-openapi-diff.py`, skill `verificar-impacto` |
| eng-026 | Contrato | HIGH | Migração de dados irreversível ou incompatível com a versão anterior durante o deploy | ler arquivos de migração (sem executar) |
| eng-027 | Testes | HIGH | Mudança recente sem teste que a cubra | `changed-files.sh` + procurar teste correspondente |
| eng-028 | Testes | HIGH | Teste que não pode falhar (sem assert, `assert True`, mock do próprio sujeito) | grep testes sem `assert`/`expect` |
| eng-029 | Testes | MEDIUM | Teste dependente de ordem, relógio ou rede | `sleep`, `now()`, URLs reais em testes |
| eng-030 | Testes | MEDIUM | Bug corrigido sem teste de regressão | `git log --grep fix` + testes |
| eng-031 | Testes | MEDIUM | Mock em excesso esconde a integração que importa | testes com mais mocks do que asserts |
| eng-032 | Qualidade | MEDIUM | Lint, formatação ou checagem de tipos não rodam no CI | workflows de CI |
| eng-033 | Qualidade | LOW | Supressões em massa (`any`, `# type: ignore`, `eslint-disable`, `noqa`) | contar ocorrências |
| eng-034 | Qualidade | MEDIUM | Regra de negócio duplicada em mais de um lugar | buscar a mesma constante/cálculo |
| eng-035 | Qualidade | LOW | Função longa ou com complexidade alta | ruff C901, eslint `complexity`, arquivos > 60 linhas por função |
| eng-036 | Qualidade | MEDIUM | Nome enganoso (`get_*` que escreve, `is_*` que muda estado) | leitura de funções com efeito colateral |
| eng-037 | Qualidade | LOW | Parâmetro booleano que troca o comportamento da função | `def f(..., flag=False)` com `if flag` grande |
| eng-038 | Qualidade | LOW | Número ou texto mágico de regra de negócio sem constante | literais repetidos em regras |
| eng-039 | Qualidade | LOW | Código morto (funções, exports, flags que não mudam nada) | `vulture`, `ts-prune`, `knip` se instalados; grep de uso |
| eng-040 | Qualidade | LOW | Comentário que contradiz o código | leitura das áreas alteradas |
| eng-041 | Qualidade | LOW | `TODO`/`FIXME`/`HACK` em caminho crítico | grep `TODO\|FIXME\|HACK` |
| eng-042 | Simplicidade | LOW | Abstração com uma única implementação e sem motivo concreto | skill `anti-overengineering` |
| eng-043 | Simplicidade | LOW | Configuração lida em vários pontos em vez de um módulo | grep `os.environ`, `process.env` |
| eng-044 | Dependências | MEDIUM | Dependências sem lockfile ou versões soltas (`*`, `latest`) | `package.json`, `requirements.txt`, `pyproject.toml` |
| eng-045 | Dependências | LOW | Duas bibliotecas para a mesma coisa (dois clientes HTTP, duas libs de data) | manifestos de dependência |
| eng-046 | Dados | LOW | Arquivo aberto sem `encoding` explícito ou texto sem normalização Unicode | grep `open(` sem `encoding=` |
| eng-047 | Dados | LOW | Saída consumida por outros com ordem não determinística | `set`/`dict` iterado em saída serializada |
| eng-048 | Repositório | LOW | Artefato gerado, build ou dependência versionados | `git ls-files` com `dist/`, `node_modules/`, `.pyc` |
| eng-049 | Repositório | LOW | README não reproduz o ambiente (comando quebrado, versão errada) | seguir os passos de setup só lendo |
| eng-050 | Repositório | LOW | Commit mistura refatoração e mudança de comportamento | `git log -p` da branch |
