---
name: test-coverage-auditor
user-invocable: false
description: Avalia a qualidade real da suíte de testes - código crítico sem testes, testes superficiais, assertions fracas, casos de borda ausentes, testes redundantes e se os testes detectariam uma regressão. Cobertura percentual não é o único indicador.
argument-hint: "[caminho ou módulo opcional]"
---

# Test Coverage Auditor

Alvo: $ARGUMENTS (se vazio, todo o projeto).

## Objetivo
Melhorar a capacidade dos testes de detectar defeitos, não apenas aumentar a porcentagem de cobertura. A pergunta central é: **se eu introduzir um bug aqui, algum teste falha?**

## Quando usar
- Antes de refatorações grandes (para saber se há rede de segurança).
- Quando bugs chegam à produção apesar de "boa cobertura".
- Para priorizar quais testes escrever primeiro.

## Quando NÃO usar
- Para escrever testes de API em massa (use api-route-tester).
- Projetos sem nenhum teste: aqui o resultado é só o plano de testes prioritário (ainda útil, mas curto).

## Pré-requisitos
- Conseguir rodar a suíte. Python: `pytest`, `pytest-cov`. Go: `go test -cover`.
- Opcional: ferramentas de mutation testing (`mutmut` ou `cosmic-ray` em Python; `go-mutesting`/`gremlins` em Go).

## Regras
1. Cobertura de linha alta com assertions fracas é um problema, não uma qualidade.
2. Priorize pelo **risco** (criticidade do código × probabilidade de mudança × complexidade), não por número de linhas.
3. Não altere código de produção; só proponha ou escreva testes se pedido.

Regras comuns (evidência, criticidade, banco, testes): `../sentinela/references/regras-comuns.md`.

## Metodologia

### Etapa 1: Contextualização
- Framework de testes, organização (unit/integration/e2e), fixtures, CI.
- Mapear os módulos críticos: regras de negócio, autenticação, persistência, integrações, código concorrente, parsing de entrada externa, criptografia.

### Etapa 2: Investigação
- Rode a cobertura com branches:
  - Python: `pytest --cov=<pacote> --cov-branch --cov-report=term-missing`
  - Go: `go test ./... -coverprofile=cover.out -covermode=atomic && go tool cover -func=cover.out`
- Cruze o relatório com o mapa de módulos críticos.
- Leia os testes dos módulos críticos e avalie cada um pelo checklist.

### Etapa 3: Validação (os testes detectam regressões?)
- Mutation testing pontual nos módulos críticos quando viável:
  - `mutmut run --paths-to-mutate app/dominio/` e `mutmut results`
  - Go: `gremlins unleash ./internal/...`
- Sem ferramenta, faça **mutação manual** em 2 ou 3 pontos críticos (inverter condição, trocar `>` por `>=`, remover validação), rode os testes e **desfaça a mudança**. Registre se algum teste falhou.
- Rode testes em ordem aleatória (`pytest -p randomly`) e repetidamente para achar testes instáveis (flaky).

### Etapas 4 e 5: Relatório e conclusão

## Checklist de análise
- [ ] Módulos críticos sem nenhum teste.
- [ ] Ramos de erro sem teste (except, `if err != nil`, timeouts, retries).
- [ ] Testes sem assertion ou só `assert response` / `assert result is not None`.
- [ ] Assertions que verificam o mock em vez do comportamento (testar a implementação, não o resultado).
- [ ] Mocks excessivos que tornam o teste incapaz de falhar.
- [ ] Testes que dependem de ordem, horário atual, rede ou estado global.
- [ ] Testes duplicados que verificam exatamente a mesma coisa.
- [ ] Casos de borda ausentes: vazio, nulo, limite, unicode, duplicado, concorrente, fuso horário.
- [ ] Testes `skip`/`xfail` esquecidos.
- [ ] Nomes de teste que não descrevem o cenário.
- [ ] Go: testes sem `-race` em código concorrente; falta de table-driven onde há muitas variações.

## Exemplos práticos

**Teste superficial:**
```python
def test_decrypt():
    assert decrypt_url(ENC, KEY)  # passa com qualquer string não vazia
```
Melhor:
```python
def test_decrypt_retorna_url_original():
    assert decrypt_url(encrypt_url("rtsp://cam/1", KEY), KEY) == "rtsp://cam/1"

def test_decrypt_com_chave_errada_falha():
    with pytest.raises(InvalidTag):
        decrypt_url(encrypt_url("rtsp://cam/1", KEY), OUTRA_KEY)

def test_decrypt_com_payload_adulterado_falha(): ...
```

**Mock que impede o teste de falhar:**
```python
mocker.patch("app.service.calcular_total", return_value=100)
assert service.fechar_pedido(p).total == 100  # testa o mock, não o cálculo
```

## Critérios de identificação
- **CRITICAL**: código de segurança, dinheiro, persistência ou concorrência sem nenhum teste efetivo.
- **HIGH**: fluxo principal com testes que não detectam mutações óbvias; ramos de erro críticos sem teste.
- **MEDIUM**: casos de borda relevantes ausentes; testes instáveis.
- **LOW**: redundância, nomes ruins, organização.

## Critérios de aprovação
- Todo módulo crítico tem testes que falham quando a lógica principal é alterada (mutações detectadas).
- Ramos de erro críticos testados.
- Suíte determinística (passa em ordem aleatória e repetida).

## Formato do relatório
1. Resumo: cobertura de linha e de branch (com a ressalva de que não é o indicador principal), módulos críticos e situação de cada um.
2. Tabela de achados: `[CRITICIDADE] | arquivo/teste | problema | evidência (ex.: mutação X sobreviveu) | teste recomendado`.
3. **Top 10 testes a escrever**, ordenados por risco, com nome sugerido e cenário.
4. Testes redundantes ou a remover.
5. Conclusão: validado, não validado, riscos restantes.

## Evitando falsos positivos
- Código trivial (getters, DTOs, configuração) sem teste não é problema relevante.
- Um teste pode estar em outro nível (integração cobrindo o unit); procure antes de dizer que falta.
- Mutação "sobrevivente" em código equivalente (a mutação não muda o comportamento) não indica falha do teste.
- Sempre desfaça mutações manuais e confirme com `git diff` que nada ficou alterado.
