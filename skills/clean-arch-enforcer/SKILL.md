---
name: clean-arch-enforcer
user-invocable: false
description: Garante, durante a criação de features, que regras de negócio não se misturem com infraestrutura - regra de dependência (domain/application sem framework, ORM, HTTP ou IA), inversão de dependência por portas (interfaces/Protocols) implementadas em adapters, e DTOs nas fronteiras dos casos de uso. Inclui trava de validação de imports. Para diagnóstico/diagramas do projeto inteiro use clean-arch.
argument-hint: "[feature ou caminho] [--gate]"
---

# Clean Architecture Enforcer

Alvo: $ARGUMENTS. Com `--gate`: só execute a validação (seção 4) e retorne aprovado/reprovado.

Diferença para clean-arch: aquela audita e desenha o projeto inteiro; esta **impõe as regras no código novo**.

## 0. Proporcionalidade
Use a estrutura de camadas que o projeto já tem (nomes de pastas incluídos). Se o projeto não tem camadas, não reestruture: aplique as regras só ao módulo da feature, com o mínimo de arquivos (ver anti-overengineering). Criar camadas em projeto sem elas é decisão do usuário.

## 1. Regras de ouro
1. **Regra de dependência**: `domain` não importa nada de fora do domínio (só biblioteca padrão e tipos puros). `application`/`usecases` importa apenas `domain` e as próprias portas. Proibido nessas camadas: frameworks web (FastAPI, Flask, Django, Express, NestJS, Gin), ORM/drivers (SQLAlchemy, Prisma, TypeORM, Mongoose, GORM, psycopg, pymongo), clientes HTTP (requests, httpx, axios, fetch wrappers), filas (celery, pika, kafka, bullmq), IA/visão (torch, cv2, ultralytics, onnxruntime, numpy quando é detalhe de inferência), SDKs de nuvem, leitura de env/config global.
2. **Inversão de dependência**: todo acesso externo (banco, HTTP, fila, arquivo, relógio, modelo de IA) é uma **porta** definida em `application` (`Protocol`/`ABC` em Python, `interface` em TS/Go/Java) e implementada em `infrastructure`/`adapters`. O caso de uso recebe a porta por construtor/parâmetro.
3. **DTOs nas fronteiras**: entrada e saída de caso de uso são objetos simples (`dataclass`, `pydantic` só se já for permitido no projeto fora da web, `type`/`interface`, `struct`). Nunca modelo do ORM, `Request`/`Response` do framework, tensor ou `ndarray`.
4. **Composição na borda**: a ligação porta → implementação acontece no ponto de entrada (main, container de DI, dependency do framework), nunca dentro do caso de uso.
5. **Regra de negócio no lugar certo**: validação de invariantes nas entidades/value objects; orquestração nos casos de uso; controllers só traduzem HTTP ↔ DTO; repositórios só persistem.
6. Uma porta por necessidade real; não crie interface para algo com uma única implementação que nunca será trocada **e** não é I/O.

## 2. Ordem de criação
1. Entidades e value objects (`domain/`).
2. DTOs de entrada/saída e portas (`application/`).
3. Caso de uso dependendo só de 1 e 2.
4. Adapters implementando as portas (`infrastructure/` ou `adapters/`).
5. Controller/rota/worker e composição.

No pipeline, a etapa de modelagem cria só 1 a 3; 4 e 5 vêm depois.

## 3. Exemplo (Python)
```python
# application/ports.py
class DetectorPort(Protocol):
    def detectar(self, imagem: bytes) -> list[Deteccao]: ...

# application/usecases/contar_veiculos.py
@dataclass(frozen=True)
class ContarVeiculosInput:
    camera_id: str
    imagem: bytes

class ContarVeiculos:
    def __init__(self, detector: DetectorPort, repo: ContagemRepository): ...
```
Errado: `from ultralytics import YOLO` ou `from sqlalchemy.orm import Session` dentro de `application/`.

## 4. Trava de validação (obrigatória antes de concluir)
Rode o script do sentinela (Python, TS/JS, Go, Java/Kotlin; ignora arquivos de teste):
```bash
bash ../sentinela/scripts/check-imports.sh <domain_dir> <application_dir>   # sem argumentos: detecta as pastas
```
- Saída 0 APROVADO, 1 REPROVADO (lista `arquivo:linha`), 3 nenhuma pasta de camada encontrada (passe as pastas).
- Lib proibida a mais no projeto: um ERE por linha em `.sentinela/imports-proibidos.txt`. Exceção justificada (ex.: `numpy` permitido no domínio): `.sentinela/imports-permitidos.txt`, decidida com o usuário.
- Se o projeto já tem ferramenta de regra de import (`import-linter`, `dependency-cruiser`, `eslint-plugin-boundaries`, `depguard`), rode-a também; ela é a fonte de verdade do projeto.

Verifique também:
- Assinaturas públicas dos casos de uso só usam DTOs/entidades.
- Nenhum caso de uso instancia adapter concreto.

Resultado: **APROVADO** ou **REPROVADO** com lista `arquivo:linha | import/violação | correção`. Reprovado: corrija e rode de novo (máx. 3 tentativas; depois, pare e reporte).
