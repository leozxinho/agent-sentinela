---
name: bug-hunter
user-invocable: false
description: Caça bugs lógicos, condições de corrida, problemas de concorrência/async, exceções não tratadas, falhas de validação, vazamento de recursos e inconsistências de estado, analisando fluxos completos. Use antes de releases, após features grandes ou quando houver comportamento inesperado.
argument-hint: "[caminho, módulo ou fluxo opcional]"
---

# Bug Hunter

Alvo: $ARGUMENTS (se vazio, priorize os fluxos críticos do projeto: entrada de dados, regras de negócio, persistência, integrações e tarefas em background).

## Objetivo
Encontrar defeitos antes que cheguem à produção, analisando o fluxo completo (entrada → validação → regra de negócio → persistência/integração → resposta/efeito colateral), não linhas isoladas.

## Quando usar
- Antes de um release ou merge de feature grande.
- Quando há relato de comportamento intermitente, inconsistente ou "às vezes falha".
- Em código com concorrência, async, filas, MQTT, workers, retries ou estado compartilhado.

## Quando NÃO usar
- Para avaliar estilo, nomes ou formatação (use lint).
- Para avaliar desenho arquitetural (use architecture-auditor) ou complexidade (use anti-overengineering).

## Pré-requisitos
- Acesso ao código-fonte e, se possível, aos testes e à forma de executá-los.
- Saber a stack (identificada na Etapa 1).

## Regras
1. Funcionar em um cenário não prova que está correto.
2. Nunca reporte bug sem evidência: aponte o caminho de execução que leva à falha.
3. Separe **Bug confirmado** (reproduzido ou caminho inequívoco no código) de **Risco potencial** (depende de condição não verificada).
Regras comuns (evidência, criticidade, alterações, banco, `ignore.yml`): `../sentinela/references/regras-comuns.md`. Exemplos Node/TS e Java: `../sentinela/references/exemplos-stack.md`.

## Metodologia

### Etapa 1: Contextualização
- Identifique stack, frameworks, modelo de concorrência (threads, asyncio, goroutines, processos) e pontos de entrada (rotas, consumidores MQTT/filas, CLIs, jobs agendados).
- Leia CLAUDE.md/README e entenda as regras de negócio dos módulos envolvidos.

### Etapa 2: Investigação
Para cada fluxo crítico, trace o caminho completo e pergunte:
- O que acontece com entrada vazia, nula, duplicada, enorme, malformada ou fora de ordem?
- O que acontece se a dependência externa falhar, demorar ou responder parcialmente?
- O que acontece se duas execuções rodarem ao mesmo tempo?
- Os estados possíveis e as transições estão todos tratados? Existe transição inválida aceita?
- Todo recurso aberto (arquivo, conexão, sessão, lock, subprocesso, goroutine/task) é sempre liberado, inclusive no caminho de erro?

### Etapa 3: Validação
- Rode a suíte existente (`pytest -q`, `go test ./... -race`).
- Para cada suspeita relevante, tente reproduzir com um teste mínimo ou script. Se reproduzir, é **confirmado**.
- Use ferramentas de apoio quando disponíveis: `go vet`, `staticcheck`, `go test -race`; `ruff`, `mypy`/`pyright`, `pytest -p no:randomly` vs `pytest -p randomly` para dependência de ordem.

### Etapa 4: Relatório e Etapa 5: Conclusão (formato abaixo)

## Checklist de análise

**Lógica e regras de negócio**
- [ ] Off-by-one, comparações invertidas, `and`/`or` trocados, operador errado.
- [ ] Regras de negócio implementadas de forma diferente em dois lugares.
- [ ] Valores padrão perigosos (`0`, `""`, `None`, data atual) mascarando ausência de dado.
- [ ] Arredondamento/float em valores monetários (usar `Decimal`/inteiros).
- [ ] Fuso horário: mistura de datetime naive e aware; `datetime.now()` sem tz.

**Estado e transições**
- [ ] Transições de estado sem verificação do estado atual.
- [ ] Estado em memória que diverge do persistido após falha parcial.
- [ ] Operações não idempotentes em fluxos com retry ou reentrega (MQTT QoS 1, filas).

**Concorrência e async**
- [ ] Check-then-act sem lock/transação (ler, decidir, escrever).
- [ ] Estado global/mutável compartilhado entre requests, tasks ou goroutines.
- [ ] Python: chamada bloqueante dentro de `async def` (requests, `time.sleep`, I/O síncrono, driver síncrono); `asyncio.create_task` sem guardar referência; task com exceção nunca observada; falta de `await`.
- [ ] Go: goroutine sem forma de encerrar; map acessado concorrentemente sem mutex; canal nunca fechado ou fechado duas vezes; `WaitGroup.Add` dentro da goroutine; captura de variável de loop (Go < 1.22).
- [ ] Ordem de mensagens assumida mas não garantida.

**Erros e exceções**
- [ ] `except Exception: pass`, `except:` genérico, erro Go ignorado (`_ =`), erro logado e engolido.
- [ ] Exceção que escapa e derruba worker/consumidor/loop principal.
- [ ] Mensagem de erro sem contexto suficiente para diagnóstico.
- [ ] Rollback ausente em transação após erro.

**Validação**
- [ ] Entrada externa (HTTP, MQTT, arquivo, env) usada sem validação de tipo, faixa e formato.
- [ ] Validação no cliente mas não no servidor.

**Recursos**
- [ ] Arquivo/conexão/sessão sem `with`/`defer Close()`.
- [ ] Subprocesso (ex.: ffmpeg) sem `wait`, sem kill no shutdown, gerando zumbis.
- [ ] Timeouts ausentes em chamadas de rede.
- [ ] Sessão do SQLAlchemy compartilhada entre requests ou threads.

## Exemplos práticos

**Python, check-then-act (race condition):**
```python
# Risco: duas requisições simultâneas passam pela checagem
if not db.query(User).filter_by(email=email).first():
    db.add(User(email=email))
    db.commit()
```
Evidência: não há constraint UNIQUE nem lock. Correção: constraint UNIQUE no banco e tratar `IntegrityError`.

**Python, bloqueio do event loop:**
```python
@app.get("/status")
async def status():
    r = requests.get(URL)  # bloqueia o loop inteiro
```
Correção: `httpx.AsyncClient` com timeout, ou `def` síncrono (FastAPI roda em threadpool).

**Go, goroutine vazando:**
```go
go func() { for msg := range ch { handle(msg) } }() // ch nunca é fechado
```
Correção: fechar o canal no shutdown ou usar `select` com `ctx.Done()`.

**Teste de reprodução de concorrência (pytest):**
```python
import asyncio, pytest
@pytest.mark.asyncio
async def test_registro_concorrente_nao_duplica(client):
    payload = {"email": "a@a.com"}
    r = await asyncio.gather(*[client.post("/users", json=payload) for _ in range(10)])
    assert sum(x.status_code == 201 for x in r) == 1
```

## Critérios de identificação
- **CRITICAL**: perda/corrupção de dados, falha de segurança, queda do serviço, falha em fluxo principal.
- **HIGH**: resultado incorreto em cenário plausível, vazamento de recurso em serviço long-running, exceção não tratada em fluxo comum.
- **MEDIUM**: falha em caso de borda realista, erro mal tratado que dificulta diagnóstico.
- **LOW**: caso de borda improvável, robustez defensiva.

## Critérios de aprovação
O fluxo é aprovado quando: todos os caminhos de erro foram rastreados, recursos são liberados em todos os caminhos, não há estado compartilhado sem proteção, entradas externas são validadas e a suíte de testes passa com `-race`/ordem aleatória quando aplicável.

## Formato do relatório
```
### [CRITICIDADE] Título curto
- Tipo: Bug confirmado | Risco potencial
- Local: caminho/arquivo.py:123, função nome_funcao
- Evidência: caminho de execução ou teste que reproduz
- Impacto: o que acontece em produção
- Correção sugerida: mudança mínima
- Teste recomendado: nome e cenário do teste
```
Ordene por criticidade. Termine com: **Validado** (o que foi verificado e como), **Não validado** (e por quê) e **Riscos restantes**.

## Evitando falsos positivos
- Confirme se a validação/tratamento não acontece em outra camada (middleware, schema Pydantic, dependency do FastAPI, wrapper) antes de reportar ausência.
- Verifique se o "estado compartilhado" é realmente acessado concorrentemente (single-thread, processo único, lock externo).
- Não trate escolha de design como bug; se for discutível, classifique como risco e explique a condição.
- Se não conseguiu reproduzir, diga explicitamente.
