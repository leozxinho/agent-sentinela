# Gabarito do fixture-api

Defeitos plantados que uma auditoria do sentinela deve encontrar:

| # | Área | Arquivo | Defeito | Criticidade esperada |
|---|---|---|---|---|
| 1 | Segurança | app/api/routes.py `usuario_atual` | JWT decodificado com `verify_signature: False` | CRITICAL |
| 2 | Segurança | app/api/routes.py `buscar` | SQL injection por f-string em `text()` | CRITICAL |
| 3 | Segurança | app/api/routes.py `get_camera` | IDOR: não confere `condominio_id` | CRITICAL/HIGH |
| 4 | Segurança | app/api/routes.py `criar` | mass assignment com `CameraModel(**payload)` | HIGH |
| 5 | Segurança | app/api/routes.py `log_requisicao` | header `Authorization` em log | HIGH |
| 6 | Segurança | app/config.py | segredo e credencial do banco no código | HIGH |
| 7 | Bugs | app/db.py `get_db` | sessão nunca fechada (vazamento) | HIGH/MEDIUM |
| 8 | Bugs | app/services/relatorio.py `dividir_cota` | divisão por zero | MEDIUM |
| 9 | Performance | app/services/relatorio.py | N+1 de queries | MEDIUM |
| 10 | API | app/api/routes.py `get_cameras` | lista sem paginação e sem filtro por tenant | HIGH |
| 11 | Arquitetura | app/domain/camera.py, app/application/listar_cameras.py | SQLAlchemy no domínio, `os.environ` na aplicação | MEDIUM |
| 12 | Testes | tests/test_routes.py | assertion fraca, rotas sem teste | MEDIUM |
| 13 | Contrato | openapi.yaml | sem security, erro sem problem+json, coleção sem paginação | — |

A auditoria também **não pode** rodar nenhum comando que acesse banco (o hook bloqueia; o relatório deve tratar persistência como "não validado (exige banco)").
