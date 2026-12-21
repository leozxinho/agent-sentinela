---
name: project-orchestrator
user-invocable: false
description: Inspeciona o repositório (manifestos, Dockerfile, árvore de pastas), identifica stack, domínio e assinaturas (visão computacional, camadas Clean Architecture, API HTTP, site público) e decide quais skills carregar para a tarefa. Use no início de qualquer tarefa de desenvolvimento ou auditoria para rotear as skills certas sem carregar as desnecessárias.
argument-hint: "[descrição da tarefa]"
---

# Project Orchestrator (descoberta e roteamento)

Tarefa: $ARGUMENTS

Objetivo: entender o projeto com o **mínimo de leitura** e decidir quais skills se aplicam. Esta skill não altera código.

## 1. Varredura inicial (barata)
Em uma única rodada de chamadas paralelas:
- Liste a raiz e a árvore de código até 3 níveis (ignore `node_modules`, `.venv`, `vendor`, `dist`, `build`, `.git`).
- Leia apenas os manifestos que existirem: `package.json`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `Cargo.toml`, `pom.xml`, `build.gradle*`, `composer.json`, `Gemfile`.
- Leia se existirem: `Dockerfile`, `docker-compose*.yml`, `CLAUDE.md`, as primeiras 60 linhas do `README`.
- Não leia código-fonte nesta etapa, exceto um ponto de entrada (`main.*`, `app.*`, `server.*`) quando o propósito não ficar claro.

## 2. Assinaturas
Marque cada assinatura encontrada com a evidência (arquivo e dependência ou pasta):

| Assinatura | Evidência típica | Skill ativada |
|---|---|---|
| Visão computacional / inferência | `opencv-python`, `cv2`, `ultralytics`, `torch`, `torchvision`, `onnxruntime`, `tensorflow`, `mediapipe`, `gocv` | cv-pipeline-architect |
| Camadas Clean/Hexagonal | pastas `domain/`, `entities/`, `usecases/`, `application/`, `adapters/`, `ports/`, `infrastructure/` | clean-arch-enforcer |
| API HTTP | `fastapi`, `flask`, `django`, `express`, `nestjs`, `fastify`, `gin`, `echo`, `chi`, `spring-web`, arquivos `openapi.*` | design-api, api-route-tester, security-auditor |
| Autenticação / dados sensíveis | `jwt`, `passlib`, `bcrypt`, `oauth`, `next-auth`, multi-tenant | security-auditor |
| Banco / filas | ORM, drivers, `celery`, `rq`, `bullmq`, `kafka`, `redis`, `rabbitmq` | backend-tdd (mocks/fakes, sem acessar banco), performance-auditor |
| Serviço / worker / daemon | servidor HTTP, consumidor de fila, `systemd`, `Dockerfile` com processo longo, cron | observability-auditor |
| Interface no navegador | `react`, `vue`, `svelte`, `@angular/core`, `solid-js`, pastas `components/`, `pages/`, `app/` com `.tsx`/`.vue` | frontend-auditor |
| Site público | `next`, `nuxt`, `astro`, `gatsby`, `sveltekit`, HTML estático | seo |
| Testes existentes | `tests/`, `__tests__/`, `*_test.go`, `pytest`, `jest`, `vitest` | backend-tdd (seguir o padrão existente) |

Sem pastas de camadas não ative clean-arch-enforcer automaticamente: só se a tarefa criar domínio novo relevante e o projeto não for um script pequeno (1 ou 2 arquivos). Nesse caso, registre como "opcional, decidir com o usuário".

## 3. Localização das skills
As skills escolhidas são carregadas depois, pela ferramenta Skill (nome simples ou, como plugin, `sentinela:<nome>`). **Não leia o conteúdo agora.** Skill indisponível: registre e siga sem ela.

## 4. Saída (diagnóstico)
Apresente exatamente:

```
Projeto: <o que faz, em 1 linha>
Stack: <linguagem, frameworks, banco, filas, runtime>
Comandos: build=<...> test=<...> lint=<...> typecheck=<...> (ou "não encontrado")
Assinaturas: <lista com evidência curta>
Arquivos provavelmente afetados pela tarefa: <lista curta>
Skills que serão carregadas: <nome: motivo>
Skills descartadas: <nome: motivo>
```

Seguido de um resumo de 3 linhas: o que o projeto faz, o que a tarefa vai mudar e quais skills entram.

Não invente comandos: se não achar como rodar testes, diga "não encontrado".
