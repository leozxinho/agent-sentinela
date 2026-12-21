---
name: performance-auditor
user-invocable: false
description: Identifica problemas de desempenho com evidência - N+1 queries, SQL ineficiente, falta de índices e paginação, operações bloqueantes, uso incorreto de async/await, gargalos de CPU, vazamento de recursos e memória e limites de escalabilidade. Não recomenda otimização sem problema ou risco concreto.
argument-hint: "[caminho, rota ou fluxo opcional]"
---

# Performance Auditor

Alvo: $ARGUMENTS (se vazio, os fluxos de maior volume ou latência do projeto).

## Objetivo
Melhorar a eficiência onde há problema ou risco concreto. Nada de otimização prematura: cada recomendação precisa de evidência (medição, análise de complexidade ou padrão comprovadamente custoso em volume realista).

## Quando usar
- Latência alta, consumo de CPU/memória crescente, timeouts, quedas sob carga.
- Antes de aumentar volume (mais condomínios, câmeras, usuários).
- Em dispositivos com recursos limitados (ex.: Raspberry Pi).

## Quando NÃO usar
- Código que roda raramente e com volume pequeno, sem queixa de desempenho.
- Para micro-otimizações de estilo.

## Pré-requisitos
- Entender volumes esperados (registros, requisições/s, número de câmeras/streams). Se não estiverem documentados, assuma ordens de grandeza explícitas e diga quais.
- Ferramentas quando disponíveis: Python `cProfile`, `py-spy`, `pyinstrument`, `tracemalloc`, `echo=True`/eventos do SQLAlchemy; Go `pprof`, `go test -bench`, `-benchmem`, `runtime/trace`. Nada que conecte a banco.

## Regras
1. Sem evidência, sem recomendação. Classifique como **Problema medido**, **Problema por análise** (ex.: N+1 visível no código) ou **Risco de escala** (aparece só em volume maior; diga qual).
2. Toda otimização proposta deve informar o ganho esperado e o custo em complexidade.
3. Não rode testes de carga contra ambientes reais.
Regras comuns (evidência, criticidade, alterações, banco, `ignore.yml`): `../sentinela/references/regras-comuns.md`. Exemplos Node/TS e Java: `../sentinela/references/exemplos-stack.md`.

## Metodologia

### Etapa 1: Contextualização
- Stack, banco/ORM, modelo de concorrência, ambiente de execução (VPS, container, Pi arm64), volumes esperados.
- Fluxos quentes: rotas mais chamadas, loops de processamento, consumidores de mensagens, jobs.

### Etapa 2: Investigação (checklist abaixo)

### Etapa 3: Validação
- Contar queries por requisição nos testes:
```python
from sqlalchemy import event
def contar_queries(engine):
    n = {"q": 0}
    @event.listens_for(engine, "before_cursor_execute")
    def _(*a, **k): n["q"] += 1
    return n
# no teste: chame a rota com 1 e com 50 registros; se o número de queries crescer junto, é N+1
```
- Não rode `EXPLAIN` nem queries: sem acesso a banco. Analise a query estaticamente (filtros, joins, índices declarados nas migrações/modelos) e conte queries por requisição com mock da sessão/driver; recomende ao usuário rodar `EXPLAIN ANALYZE` ele mesmo quando necessário.
- Perfil: `py-spy record -o perfil.svg -- python -m app`, `pyinstrument`; Go `go test -bench . -benchmem -cpuprofile cpu.out` e `go tool pprof`.
- Memória: `tracemalloc` (snapshots antes/depois), Go `pprof heap`; observe crescimento contínuo em serviços long-running.
- Concorrência/bloqueio: em asyncio, `PYTHONASYNCIODEBUG=1` / `loop.slow_callback_duration` para detectar callbacks lentos.

### Etapas 4 e 5: Relatório e conclusão

## Checklist de análise

**Banco de dados**
- [ ] N+1: acesso a relacionamento dentro de loop sem `selectinload`/`joinedload`.
- [ ] `SELECT *` / carregar entidades inteiras quando só poucos campos são usados.
- [ ] Filtros, joins e ordenações em colunas sem índice.
- [ ] Listagens sem paginação ou com `OFFSET` alto em tabelas grandes (considere keyset).
- [ ] `count()` desnecessário, queries repetidas na mesma requisição sem reaproveitar.
- [ ] Commit dentro de loop; inserts individuais onde cabe bulk.
- [ ] Pool de conexões mal dimensionado; conexões não devolvidas.

**Async e bloqueio**
- [ ] I/O síncrono dentro de `async def` (requests, driver síncrono, leitura de arquivo grande, `time.sleep`, CPU pesada).
- [ ] `await` sequencial onde chamadas independentes poderiam ir com `asyncio.gather` (com limite).
- [ ] Concorrência ilimitada (milhares de tasks/goroutines) sem semáforo/worker pool.
- [ ] Go: lock segurado durante I/O; canal sem buffer em caminho quente causando contenção.

**Processamento e memória**
- [ ] Algoritmos O(n²) em listas que crescem; busca linear onde caberia dict/set.
- [ ] Carregar arquivo/resultado inteiro em memória em vez de streaming.
- [ ] Caches sem limite (crescimento infinito); listas/maps globais que só crescem.
- [ ] Serialização/criptografia repetida desnecessariamente no caminho quente.
- [ ] Subprocessos (ex.: ffmpeg) reiniciando em loop apertado sem backoff, consumindo CPU.

**Rede e escalabilidade**
- [ ] Chamadas externas sem timeout, sem reuso de conexão (cliente HTTP criado por requisição).
- [ ] Estado em memória que impede rodar mais de uma instância.
- [ ] Retry sem backoff/jitter (tempestade de reconexão).

## Exemplos práticos

**N+1 (SQLAlchemy 2.x):**
```python
conds = db.scalars(select(Condominio)).all()
for c in conds:
    print(len(c.cameras))  # 1 query por condomínio
# correção:
conds = db.scalars(select(Condominio).options(selectinload(Condominio.cameras))).all()
```

**Listagem sem paginação (FastAPI):**
```python
@router.get("/eventos")
def listar(limit: int = Query(50, le=200), cursor: int | None = None, db=Depends(get_db)):
    q = select(Evento).order_by(Evento.id.desc()).limit(limit)
    if cursor: q = q.where(Evento.id < cursor)
    return db.scalars(q).all()
```

**Go, cliente HTTP por requisição:**
```go
c := &http.Client{} // criado a cada chamada: sem reuso de conexões
```
Correção: um `*http.Client` compartilhado, com `Timeout` definido.

## Critérios de identificação
- **CRITICAL**: degradação que já derruba o serviço ou causa timeout em fluxo principal; vazamento de memória em serviço long-running.
- **HIGH**: N+1 ou bloqueio do event loop em rota frequente; listagem sem limite em tabela que cresce.
- **MEDIUM**: falta de índice provável, concorrência ilimitada, cliente sem reuso.
- **LOW**: melhorias com ganho pequeno ou só em volumes distantes.

## Critérios de aprovação
Número de queries por requisição constante em relação ao volume; nenhuma operação bloqueante em código async; listagens paginadas; memória estável em execução prolongada; chamadas externas com timeout e reuso de conexão.

## Formato do relatório
```
### [CRITICIDADE] Título
- Classificação: Problema medido | Problema por análise | Risco de escala (a partir de qual volume)
- Local: arquivo:linha, função/rota
- Evidência: medição (antes), contagem de queries, EXPLAIN, perfil, análise de complexidade
- Impacto: latência, CPU, memória, custo, limite de escala
- Correção: mudança concreta e custo em complexidade
- Teste recomendado: teste/benchmark que evita regressão (ex.: assert número de queries)
```
Conclusão: o que foi medido, o que é estimativa, volumes assumidos e riscos restantes.

## Evitando falsos positivos
- Lazy loading em relacionamento que nunca é acessado em loop não é N+1.
- Sem acesso a banco, achados de índice/plano são **risco potencial** até o usuário confirmar com `EXPLAIN ANALYZE`.
- `def` síncrono em FastAPI roda em threadpool e não bloqueia o loop; só `async def` com I/O síncrono bloqueia.
- Um problema em volume de 1 milhão de registros não é prioridade num sistema com 500; registre como risco de escala.
