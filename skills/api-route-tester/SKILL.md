---
name: api-route-tester
user-invocable: false
description: Mapeia e testa endpoints REST com mocks e dados controlados (status codes, payloads, parâmetros, autenticação JWT, autorização, recursos inexistentes, timeouts e falhas de dependências como banco, Redis, MQTT e APIs externas), sem depender de infraestrutura real.
argument-hint: "[rota, prefixo ou módulo opcional] [--write para criar os testes]"
---

# API Route Tester

Alvo: $ARGUMENTS (se vazio, todas as rotas). Com `--write`, cria/atualiza os arquivos de teste; sem ele, entrega o plano de testes e executa apenas os testes já existentes.

## Objetivo
Garantir que cada rota se comporta corretamente em cenários de sucesso, falha, borda e falha de dependência, verificando o comportamento real da aplicação sem acessar serviços externos ou produção.

## Quando usar
- Projeto expõe API HTTP (FastAPI, Flask, Django REST, Starlette, Go net/http, chi, gin, echo, fiber).
- Após criar/alterar rotas, autenticação, permissões ou schemas.

## Quando NÃO usar
- Projetos sem API HTTP (CLI, agentes só com MQTT, bibliotecas). Para consumidores MQTT, use os mesmos princípios de mock apenas se pedido.
- Testes de carga/stress (fora do escopo).

## Pré-requisitos
- Conseguir instanciar a aplicação em teste (app factory, `app` importável, `http.Handler`).
- Python: `pytest`, `httpx`/`TestClient`, `pytest-asyncio` ou `anyio` se async. Go: `net/http/httptest`.
- Use o que o projeto já tem; só adicione dependência de teste com justificativa.

## Regras
Siga `../sentinela/references/regras-comuns.md` (exemplos Node/TS e Java em `../sentinela/references/exemplos-stack.md`).
1. Nunca chamar serviços reais (MQTT broker real, APIs de terceiros). Sem acesso a banco, nem de teste (`../sentinela/references/regras-comuns.md`, seção Banco de dados): persistência só com fakes do repositório ou mocks da sessão/driver. Isole com dependency overrides, fakes e mocks.
2. Um teste aprovado precisa **verificar o resultado**: status, corpo, headers e efeitos colaterais (registro gravado, mensagem publicada, chamada feita com os argumentos certos). "Não lançou exceção" não basta.
3. Mocks nas bordas (rede, banco, broker, relógio), não na lógica que está sendo testada.
4. Respeite a estrutura de testes existente (pastas, fixtures, nomes).

## Metodologia

### Etapa 1: Contextualização
- Framework, como a app é criada, como dependências são injetadas (FastAPI `Depends`, contexto, construtores Go).
- Esquema de autenticação (JWT: algoritmo, segredo/chave, claims, expiração) e modelo de permissões (roles, ownership, tenant/condomínio).
- Fixtures e testes existentes.

### Etapa 2: Investigação (inventário de rotas)
Gere a tabela: `MÉTODO | caminho | auth? | permissão | params/body | respostas esperadas | dependências externas`.
- FastAPI: percorra `app.routes` ou leia `/openapi.json` via `TestClient`.
- Go: registros em `mux.HandleFunc`, `r.Get(...)`, `router.Group(...)`.

### Etapa 3: Validação (matriz de cenários por rota)
| Cenário | Esperado típico |
|---|---|
| Sucesso com payload válido | 200/201/204 + corpo/efeito correto |
| Campo obrigatório ausente / tipo errado / valor fora da faixa | 400/422 com erro claro |
| Corpo vazio, JSON malformado, payload enorme | 400/413/422, sem 500 |
| Sem token | 401 |
| Token expirado, assinatura inválida, `alg: none`, claims ausentes | 401 |
| Usuário autenticado sem permissão | 403 |
| Recurso de outro usuário/tenant (IDOR) | 403 ou 404, nunca 200 |
| Registro inexistente | 404 |
| Conflito/duplicado | 409 (se aplicável) |
| Dependência fora do ar / timeout | 502/503/504 tratado, sem vazar stack trace |
| Concorrência relevante (criação duplicada, saldo) | Resultado consistente |
| Paginação e filtros | Limites respeitados, parâmetros inválidos rejeitados |

Execute: `pytest -q tests/api` ou `go test ./... -run TestAPI -race`. Reporte falhas reais.

## Exemplos práticos

**FastAPI com override de dependências e repositório fake (sem banco):**
```python
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.deps import get_camera_repo
from app.auth import get_current_user

class FakeCameraRepo:  # implementa a mesma interface do repositório real, sem banco
    def __init__(self, cameras=()):
        self._db = {c.id: c for c in cameras}
    def get(self, id, condominio_id):
        c = self._db.get(id)
        return c if c and c.condominio_id == condominio_id else None

@pytest.fixture
def repo():
    return FakeCameraRepo()

@pytest.fixture
def client(repo):
    app.dependency_overrides[get_camera_repo] = lambda: repo
    yield TestClient(app)
    app.dependency_overrides.clear()

def as_user(user):
    app.dependency_overrides[get_current_user] = lambda: user

def test_camera_inexistente_retorna_404(client):
    as_user(User(id=1, role="admin"))
    r = client.get("/cameras/999")
    assert r.status_code == 404
    assert r.json()["detail"]

def test_usuario_nao_acessa_camera_de_outro_condominio(client, camera_cond_2):
    as_user(User(id=1, condominio_id=1, role="sindico"))
    r = client.get(f"/cameras/{camera_cond_2.id}")
    assert r.status_code in (403, 404)
```
Observação: comportamentos que dependem do banco (constraints, locks, tipos específicos) não são validados com mocks; registre-os no relatório como "não validado (exige banco)".

**JWT real, não só override (para testar a validação do token):**
```python
import jwt, time
def make_token(sub="1", exp=60, key=SECRET, alg="HS256"):
    return jwt.encode({"sub": sub, "exp": int(time.time()) + exp}, key, algorithm=alg)

def test_token_expirado(client):
    r = client.get("/me", headers={"Authorization": f"Bearer {make_token(exp=-10)}"})
    assert r.status_code == 401
```

**Dependência externa com falha (httpx + respx, MQTT com mock):**
```python
import respx, httpx
@respx.mock
def test_vps_indisponivel_retorna_503(client):
    respx.post("https://vps/api/streams").mock(side_effect=httpx.ConnectTimeout("t"))
    r = client.post("/cameras", json=VALID)
    assert r.status_code == 503

def test_publica_no_mqtt(client, mocker):
    pub = mocker.patch("app.mqtt.client.publish")
    client.post("/cameras", json=VALID)
    pub.assert_called_once()
    assert pub.call_args.args[0] == "gateways/abc/register_camera"
```

**Go com httptest e fake:**
```go
func TestGetCamera_NotFound(t *testing.T) {
    srv := NewServer(&fakeRepo{cams: map[string]Camera{}})
    req := httptest.NewRequest(http.MethodGet, "/cameras/999", nil)
    rec := httptest.NewRecorder()
    srv.ServeHTTP(rec, req)
    if rec.Code != http.StatusNotFound { t.Fatalf("got %d", rec.Code) }
}
```

## Critérios de identificação
- **CRITICAL**: rota protegida acessível sem token; IDOR; 500 com stack trace/segredo na resposta; operação destrutiva sem autorização.
- **HIGH**: payload inválido gera 500; status code errado em fluxo principal; dependência fora do ar derruba a rota sem tratamento.
- **MEDIUM**: mensagem de erro inconsistente; falta 404/409 adequado; paginação sem limite.
- **LOW**: inconsistências de contrato menores (formato de campo, header).

## Critérios de aprovação
Toda rota tem ao menos: sucesso, validação, autenticação, autorização (se protegida), inexistente (se busca por id) e falha de dependência (se houver). Testes passam isoladamente e em ordem aleatória, sem rede externa.

## Formato do relatório
1. Inventário de rotas (tabela).
2. Matriz rota × cenário: ✅ testado e passou, ❌ falhou, ⚠️ sem teste.
3. Falhas encontradas no formato: `[CRITICIDADE] | rota | cenário | esperado vs obtido | evidência | correção | teste`.
4. Testes criados (com `--write`): arquivos e o que cobrem.
5. Conclusão: validado, não validado (ex.: comportamento específico do Postgres), riscos restantes.

## Evitando falsos positivos
- Override de autenticação testa a rota, não a validação do JWT: tenha também testes com tokens reais.
- 404 em vez de 403 para recursos de outro tenant pode ser decisão intencional (não revelar existência).
- Mocks/fakes de persistência não reproduzem constraints, locks e transações do banco real.
- Confirme o contrato esperado (OpenAPI, documentação, frontend) antes de afirmar que um status code está errado.
