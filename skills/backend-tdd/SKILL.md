---
name: backend-tdd
user-invocable: false
description: Escreve testes unitários e de integração alinhados à arquitetura do projeto (Clean/Hexagonal ou camadas simples) a partir do spec e do contrato - casos de borda mapeados, dependências externas isoladas só com fakes de portas e mocks padronizados (nunca banco real ou de teste), e cobertura mínima nos caminhos críticos. Use para TDD de features novas ou para cobrir código crítico sem testes.
argument-hint: "[spec, módulo ou caminho] [--red | --green]"
---

# Backend TDD

Alvo: $ARGUMENTS. `--red`: escrever testes que devem falhar (antes da implementação). `--green`: rodar e fazer passar (depois). Sem flag: escrever e rodar.

Diferença para test-coverage-auditor: aquela **avalia** a suíte; esta **escreve** testes.

Siga `../sentinela/references/regras-comuns.md`. Exemplos Node/TS e Java em `../sentinela/references/exemplos-stack.md`.

## 0. Seguir o padrão do projeto
Antes de escrever, leia 1 ou 2 testes existentes e a configuração (`pytest.ini`, `conftest.py`, `jest.config.*`, `vitest.config.*`, `*_test.go`). Use o mesmo framework, estrutura de pastas, nomes, fixtures e helpers. Não adicione framework de teste novo sem perguntar.

## 1. Mapa de casos (antes de escrever código de teste)
A partir dos critérios de aceite do spec e do contrato OpenAPI, liste em tabela `Caso | Camada | Tipo | Entrada | Resultado esperado`:
- **Caminho feliz** de cada requisito.
- **Bordas**: vazio, nulo, limite exato (0, 1, máximo, máximo+1), unicode, duplicado, ordem, fuso horário/datas, arredondamento.
- **Erros**: validação, recurso inexistente, outro tenant (deve dar 404/403), conflito, dependência fora do ar, timeout, resposta malformada da dependência.
- **Concorrência** quando houver estado compartilhado: duas requisições simultâneas, reentrega de mensagem (idempotência).
- **Segurança**: sem token, token expirado, role insuficiente, campos proibidos no payload.

## 2. Pirâmide por camada
| Camada | Tipo de teste | Dependências |
|---|---|---|
| Domain (entidades, value objects) | unitário puro | nenhuma; sem mock |
| Application (casos de uso) | unitário | **fakes em memória das portas** (classe que implementa a interface), preferidos a mocks |
| Adapters de persistência (repositório) | unitário com mock | mock da sessão/driver/ORM (`unittest.mock`, `pytest-mock`, `jest.mock`, `sqlmock` em Go) verificando a query/chamada e o mapeamento linha → entidade; **sem conexão** |
| Adapters externos (cliente HTTP, fila, storage, inferência) | integração com fake | servidor fake local (`respx`, `nock`, `msw`, `httptest`), `fakeredis`/fila em memória, modelo fake |
| Rotas HTTP | integração/contrato | TestClient/supertest/httptest com casos de uso fakeados; validar contra o OpenAPI |

Sem camadas explícitas: teste a função de serviço com fakes nas bordas de I/O e as rotas via TestClient.

## 3. Regras de isolamento
- Nada de rede real, banco de produção, relógio real ou aleatoriedade sem semente: injete `Clock`, gerador de ids e semente.
- Mocks só na fronteira (portas/clients externos), nunca da unidade sob teste nem de detalhes internos.
- Um padrão de fake por porta, reutilizado (`tests/fakes/`), em vez de mocks ad hoc repetidos.
- Sem acesso a banco, nem de teste (`../sentinela/references/regras-comuns.md`, seção Banco de dados): persistência só com fakes do repositório ou mocks da sessão/driver. Fakes de repositório em memória (`dict`/lista) para casos de uso; mocks de sessão/driver só para testar o próprio adapter.
- Fake de repositório precisa respeitar o contrato da porta (unicidade, "não encontrado", filtro por tenant), senão o teste passa com comportamento que o banco não teria. Registre no relatório o que só um banco real validaria (constraints, locks, tipos específicos, migrações).
- Modelos de IA em teste: use um adaptador fake que retorna detecções fixas; teste o adaptador real só com um modelo minúsculo ou marcado como `slow`.

## 4. Qualidade das assertions
- Verifique o valor/estado resultante e efeitos (o que foi salvo, publicado, retornado), não só "não lançou exceção" nem só o status code.
- Erros: verifique tipo e `code`/`type` do problem+json.
- Um comportamento por teste; nome descreve cenário e resultado (`test_cria_camera_de_outro_condominio_retorna_404`).
- Arrange-Act-Assert visível; sem lógica condicional dentro do teste.

## 5. Ciclo
1. `--red`: escreva os testes e rode só eles. **Precisam falhar pelo motivo certo** (assert ou import ausente da feature), não por erro de sintaxe ou fixture.
2. Implementação acontece fora desta skill.
3. `--green`: rode os testes da feature, depois a suíte completa uma vez. Falha: corrija a implementação, não enfraqueça o teste. Só altere um teste se ele estiver errado em relação ao spec, e diga isso.

## 6. Cobertura mínima
- Caminhos críticos (regra de negócio, autorização, dinheiro, dados pessoais, pipeline de inferência): **100% das ramificações relevantes cobertas por algum teste** e todos os casos de erro do mapa.
- Módulos novos: meta de 80% de linhas (`pytest --cov=<pkg> --cov-branch`, `go test -cover`, `vitest --coverage`), se a ferramenta já existir no projeto.
- Cobertura alta com assertions fracas não conta: prefira menos testes que detectam regressão.

## Saída
- Tabela do mapa de casos com status (passou/falhou/skip e motivo).
- Comando exato usado e resumo da saída.
- Cobertura dos módulos alterados, se medida.
- Lacunas conhecidas.
