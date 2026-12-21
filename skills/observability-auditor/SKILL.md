---
name: observability-auditor
user-invocable: false
description: Audita observabilidade e resiliência de serviços, APIs e workers - logs estruturados e correlação, métricas RED/USE, tracing, health checks (liveness/readiness), timeouts em toda chamada externa, retries com backoff e jitter, idempotência, graceful shutdown e tratamento de falha de dependências. Use antes de produção ou após incidentes difíceis de diagnosticar.
argument-hint: "[caminho ou serviço opcional]"
---

# Observability Auditor

Alvo: $ARGUMENTS (se vazio, todos os serviços e workers). Siga `../sentinela/references/regras-comuns.md`.

Fronteira: vazamento de segredo em log é `security-auditor` (referencie); gargalo de desempenho é `performance-auditor`. Aqui: **dá para saber o que aconteceu e o sistema se recupera sozinho?**

## Proporcionalidade
Script, CLI ou biblioteca: só logs de erro e timeouts. Não recomende OpenTelemetry, Prometheus ou circuit breaker para um serviço pequeno sem problema concreto. Use o que o projeto já tem.

## Checklist

**Logs**
- [ ] Logger configurado uma vez, com nível por ambiente; sem `print`/`console.log` em código de serviço.
- [ ] Logs estruturados (JSON ou chave=valor) em produção, com `timestamp`, `nivel`, `servico`, `mensagem`.
- [ ] ID de correlação (`request_id`/`trace_id`) gerado ou propagado (`X-Request-ID`, `traceparent`) e presente em todos os logs da requisição e das tarefas que ela dispara.
- [ ] Exceção logada uma vez, com stack trace, no ponto em que é tratada (não em toda camada).
- [ ] Erros esperados (validação, 404) não logados como `ERROR`; falhas reais não engolidas (`except: pass`, `catch {}`).
- [ ] Sem dados pessoais e segredos (referencie security-auditor se achar).

**Métricas e tracing**
- [ ] RED para APIs (taxa, erros, duração por rota) e USE para workers/filas (uso, saturação, erros; tamanho e idade da fila).
- [ ] Rótulos de métrica com cardinalidade limitada (nunca `user_id`, URL completa ou id de recurso).
- [ ] Tracing: se o projeto usa OpenTelemetry, contexto propagado em HTTP de saída, filas e tarefas assíncronas.
- [ ] Métricas de negócio críticas (ex.: câmeras offline, falhas de inferência) quando o domínio pede.

**Health checks**
- [ ] `liveness` barato, sem dependências (não reinicia o pod porque o banco caiu).
- [ ] `readiness` verifica dependências necessárias para atender, com timeout curto.
- [ ] Health não exige auth mas não expõe versões internas, configuração ou erros detalhados.

**Chamadas externas e resiliência**
- [ ] **Todo** cliente HTTP, driver, broker e subprocesso com timeout explícito (conexão e leitura). Ex.: `requests` sem `timeout=`, `httpx` sem config, `fetch` sem `AbortSignal.timeout`, `http.Client{}` sem `Timeout`, `exec.Command` sem `Context`.
- [ ] Retry só em erro transitório (timeout, 429, 502/503/504), com backoff exponencial + jitter e limite; nunca em 4xx de validação; respeita `Retry-After`.
- [ ] Retry de operação com efeito colateral exige idempotência (chave de idempotência, upsert, deduplicação de mensagem).
- [ ] Workers: `ack` após processar, `max_retries`, dead-letter queue, tarefa idempotente, visibilidade/timeout maior que a duração da tarefa.
- [ ] Falha de dependência não derruba o processo inteiro: degradação explícita (cache, resposta parcial, 503 com `Retry-After`).
- [ ] Pool de conexões com limite e timeout de aquisição; sem conexão nova por requisição.
- [ ] Circuit breaker só onde há dependência lenta que comprovadamente causa cascata.

**Ciclo de vida**
- [ ] Graceful shutdown: tratar `SIGTERM`, parar de aceitar trabalho, terminar ou devolver o que está em andamento, fechar conexões dentro do prazo do orquestrador.
- [ ] Configuração validada na inicialização (falhar cedo com mensagem clara se faltar variável).
- [ ] Tarefas de background (`asyncio.create_task`, goroutines, `setInterval`) com tratamento de erro e cancelamento.

## Validação
Análise de código e configuração (Dockerfile, manifests, compose, systemd). Teste falhas de dependência com mocks (timeout, 503, conexão recusada) sem subir infraestrutura nem acessar banco. O que exigir ambiente real (comportamento sob carga, reinício de pod): "não validado".

## Relatório
Use a tabela única do sentinela (área **Observabilidade**). Para cada achado: cenário de incidente que ficaria invisível ou sem recuperação, evidência, correção mínima e teste recomendado (ex.: mock que estoura timeout e verifica retry com limite).
