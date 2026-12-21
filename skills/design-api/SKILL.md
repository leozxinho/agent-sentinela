---
name: design-api
user-invocable: false
description: Transforma um requisito de negócio em contrato de API antes da implementação - recursos e rotas RESTful, schema OpenAPI 3.1, erros padronizados RFC 9457/7807 (problem+json), paginação, filtros, versionamento, idempotência e autenticação. Use ao criar ou alterar endpoints HTTP.
argument-hint: "[requisito ou caminho do spec]"
---

# Design de API (contrato antes do código)

Requisito: $ARGUMENTS (no pipeline: `.sentinela/<slug>/spec.md`).

Saída: contrato OpenAPI aprovado pelo usuário. Não implemente rotas nesta skill.

## 0. Respeite o que existe
Antes de propor, procure o padrão atual do projeto (rg por rotas, `openapi`, `swagger`, handlers de erro, paginação). **Se o projeto já tem convenção (nomes, envelope de resposta, formato de erro, paginação), siga-a**, mesmo que difira desta skill, e registre a diferença. Mudar convenção é decisão do usuário.

## 1. Recursos e rotas
- Substantivos no plural, sem verbos: `GET /cameras`, `POST /cameras`, `GET /cameras/{id}`, `PATCH /cameras/{id}`, `DELETE /cameras/{id}`.
- Sub-recurso só quando há posse real: `/condominios/{id}/cameras`.
- Ações que não são CRUD: sub-recurso de ação (`POST /cameras/{id}/reinicios`) ou, se o projeto já usa, `POST /cameras/{id}:reiniciar`.
- Métodos com semântica correta: `GET` seguro, `PUT`/`DELETE` idempotentes, `PATCH` parcial.
- Nomes de campos em um único estilo (o do projeto; padrão `snake_case` em Python, `camelCase` em JS).

## 2. Status codes
`200` leitura/atualização com corpo · `201` criação com header `Location` · `202` processamento assíncrono (retornar id do job e rota de status) · `204` sem corpo · `400` payload malformado · `401` sem autenticação · `403` autenticado sem permissão · `404` inexistente **ou de outro tenant** (não revele existência) · `409` conflito/estado · `412` pré-condição (`If-Match`) · `422` validação de regra · `429` rate limit com `Retry-After` · `5xx` nunca para erro do cliente.

## 3. Erros padronizados (RFC 9457, sucessora da 7807)
`Content-Type: application/problem+json`
```json
{
  "type": "https://api.exemplo.com/erros/validacao",
  "title": "Dados inválidos",
  "status": 422,
  "detail": "O campo 'url' precisa ser rtsp://",
  "instance": "/cameras",
  "errors": [{"field": "url", "code": "formato_invalido", "message": "..."}]
}
```
- Catálogo de `type` documentado; `code` estável para o cliente tratar.
- Nunca stack trace, SQL, caminho de arquivo ou segredo no corpo do erro.

## 4. Paginação, filtros e ordenação
- Toda coleção é paginada, com `limit` padrão (ex.: 20) e máximo (ex.: 100) validados.
- Cursor (`?cursor=...&limit=`) para listas grandes ou que mudam; offset (`?page=&page_size=`) aceitável para listas pequenas e estáveis. Escolha uma por API.
- Resposta: `{"items": [...], "next_cursor": "..." }` (ou o envelope existente do projeto).
- Filtros como query params explícitos e com allowlist; ordenação `?sort=-criado_em` com allowlist de campos (evita injeção e índice ausente).

## 5. Versionamento e compatibilidade
- Uma estratégia: prefixo `/v1` (padrão) ou header. Não misture.
- Mudança que quebra cliente (remover/renomear campo, mudar tipo, novo campo obrigatório) exige nova versão ou período de depreciação (`Deprecation`, `Sunset`).
- Adicionar campo opcional não quebra: clientes devem ignorar campos desconhecidos.

## 6. Segurança e robustez no contrato
- `securitySchemes` definido; cada operação declara se exige auth e qual escopo/role.
- Recurso de tenant sempre filtrado pelo tenant do token, nunca por id vindo do cliente.
- Schemas de entrada com `additionalProperties: false`, limites (`maxLength`, `maximum`, `maxItems`) e formatos; campos como `role`, `owner_id`, `is_admin` fora do schema de entrada (mass assignment).
- `POST` com efeito financeiro ou externo aceita `Idempotency-Key`.
- Uploads: tamanho máximo e tipos aceitos declarados.
- Rate limit documentado nas rotas sensíveis (login, tokens, operações caras).

## 7. Artefato de saída
Gere `.sentinela/<slug>/openapi.yaml` (OpenAPI 3.1) com: `x-requisitos: [R1, ...]` em cada operação (os requisitos do `spec.md` que a justificam; o `check-trace.py` reprova rota sem requisito), paths, schemas de request e response separados (DTOs, nunca o modelo do ORM), exemplos, respostas de erro referenciando um `Problem` comum e `securitySchemes`. Se o projeto gera OpenAPI a partir do código (FastAPI, NestJS), o arquivo é o contrato de referência para os testes, e a implementação deve gerar um schema equivalente.

Valide com o gate do sentinela: `python3 ../sentinela/scripts/check-openapi.py .sentinela/<slug>/openapi.yaml` (0 aprovado, 1 reprovado, 2 inválido). Ele confere versão 3.x, 2xx em toda operação, segurança declarada, erros `application/problem+json`, paginação em coleções e avisa sobre `Location` em 201, `additionalProperties`, `maximum` em `limit` e versionamento. Se o projeto já usa `@redocly/cli` ou `spectral`, rode também.

Apresente ao usuário uma tabela `Método | Rota | Auth | Sucesso | Erros` e peça aprovação antes de implementar.
