---
name: dev-pipeline
description: Orquestra a ordem obrigatória de execução das skills para novas features (máquina de estados com quality gates) - diagnóstico, desafio do escopo, contrato de API, modelagem limpa, testes primeiro, implementação (incluindo visão computacional) e validação final de testes, arquitetura e segurança. Cada etapa gera um artefato que alimenta a próxima e bloqueia o avanço se o critério falhar. Use para criar ou alterar features com segurança.
argument-hint: "<descrição da feature> [--from=<etapa>] [--skip-grill]"
---

# Dev Pipeline (orquestrador de sequência)

Feature: $ARGUMENTS

Esta skill só controla **ordem, artefatos e gates**. As regras técnicas estão nas skills de cada etapa. Carregue o `SKILL.md` de cada skill **somente ao entrar na etapa** (`.claude/skills/<nome>/SKILL.md` do projeto, senão `~/.claude/skills/<nome>/SKILL.md`). Etapa pulada: não leia a skill.

## Regras do fluxo
1. Execute as etapas estritamente na ordem. Nunca escreva código de produção antes da Etapa 5.
2. Cada etapa só começa se o gate da anterior passou. Gate reprovado: corrija dentro da mesma etapa e reavalie (máx. 3 tentativas). Na terceira falha, **pare** e reporte ao usuário o estado e o bloqueio.
3. Etapas condicionais são decididas pelo diagnóstico da Etapa 1, não por suposição. Etapa pulada: registre `PULADA: motivo`.
4. Artefatos ficam em `.sentinela/<slug>/` (slug curto da feature). Sugira adicionar `.sentinela/` ao `.gitignore` se o usuário não quiser versioná-los; não edite o `.gitignore` sem perguntar.
5. Mantenha `.sentinela/<slug>/estado.md` atualizado ao fim de cada etapa: etapa atual, gates aprovados, decisões, pendências. Ele permite retomar com `--from=<etapa>` sem refazer investigação.
6. Pontos de aprovação do usuário (Etapas 1, 2 e 3) são obrigatórios: pergunte e espere.
7. Nunca faça commit; não use comandos git destrutivos.
8. Siga `../sentinela/references/regras-comuns.md`. Sem acesso a banco, nem de teste (`../sentinela/references/regras-comuns.md`, seção Banco de dados): persistência só com fakes do repositório ou mocks da sessão/driver. Nada de migrações nem seeds.
9. Scripts dos gates em `../sentinela/scripts/` (chame de `$S`). Ao iniciar: `mkdir -p .sentinela && date +%s > .sentinela/ativo` (liga o bloqueio de banco). Ao terminar ou ficar BLOQUEADA: `rm -f .sentinela/ativo`.

## Etapa 1: Diagnóstico e escopo
- **Skill:** project-orchestrator (com a descrição da feature).
- **Artefato:** `estado.md` com o diagnóstico e as skills selecionadas.
- **Gate:** objetivo e arquivos afetados confirmados pelo usuário; comandos de teste identificados (ou ausência registrada); git com estado conhecido (`git status`).

## Etapa 2: Desafio da ideia
- **Skill:** grill-me. Pule só com `--skip-grill` **e** feature trivial (1 ou 2 arquivos, sem contrato público, sem dados novos).
- **Entrada:** descrição + diagnóstico.
- **Artefato:** `spec.md` (requisitos numerados e critérios de aceite).
- **Gate:** spec aprovado pelo usuário; todo requisito tem critério de aceite verificável.

## Etapa 3: Contrato de API (condicional: feature expõe ou altera HTTP)
- **Skill:** design-api.
- **Entrada:** `spec.md`.
- **Artefato:** `openapi.yaml`.
- **Gate:** `python3 $S/check-openapi.py .sentinela/<slug>/openapi.yaml` APROVADO (saída 0) e contrato aprovado pelo usuário. Avisos do script: mostre ao usuário junto com a tabela de rotas.

## Etapa 4: Modelagem (domínio, DTOs, portas) e testes vermelhos
- **Skills:** clean-arch-enforcer (criar só entidades, DTOs, portas e o esqueleto do caso de uso) e, em seguida, backend-tdd `--red`.
- Sem camadas no projeto: crie apenas os tipos e a interface de I/O mínimos no módulo da feature (proporcionalidade).
- **Entrada:** `spec.md`, `openapi.yaml`.
- **Artefato:** arquivos de domínio/aplicação + testes; mapa de casos em `testes.md`.
- **Gate A:** `bash $S/check-imports.sh <pastas de domínio e aplicação>` com saída 0 (nenhum import de framework, ORM, HTTP, IA ou leitura de ambiente). Saída 3 (projeto sem camadas): passe a pasta do módulo da feature onde ficam os tipos e o caso de uso.
- **Gate B:** testes novos rodam e **falham pelo motivo certo** (comportamento ausente), sem erro de coleta/sintaxe.

## Etapa 5: Implementação
- **Skill:** cv-pipeline-architect se o diagnóstico encontrou visão computacional/inferência; senão, implemente adapters, rotas e workers seguindo os padrões do projeto e as regras do clean-arch-enforcer.
- Implemente nesta ordem: caso de uso → adapters (implementando as portas da Etapa 4) → rotas/workers → composição.
- Não altere portas nem testes da Etapa 4 para "caber" na implementação. Se o design estiver errado, volte à Etapa 4, explique e reavalie o gate.
- **Gate:** build, lint e type-check do projeto passam (os que existirem).

## Etapa 6: Testes verdes e validação final
- **Skills:** backend-tdd `--green`; depois clean-arch-enforcer `--gate`; depois security-auditor restrito aos arquivos da feature (rotas, auth, entrada, logs, segredos).
- **Gate final (todos obrigatórios):**
  - testes da feature e suíte completa passando (falhas pré-existentes da linha de base registradas, não atribuídas à feature);
  - critérios de aceite do `spec.md` todos cobertos por teste;
  - `check-imports.sh` com saída 0;
  - nenhum achado CRITICAL ou HIGH de segurança aberto;
  - rotas implementadas conferem com `openapi.yaml` (métodos, status, schemas de erro); se o framework gera o schema (FastAPI, NestJS), exporte-o e rode `check-openapi.py` nele também;
  - nenhum comando bloqueado pelo hook de banco foi contornado.

## Relatório final
```
Feature: <nome>   Status: CONCLUÍDA | BLOQUEADA na Etapa N
Etapas: 1 ✔ | 2 ✔ | 3 PULADA (sem HTTP) | 4 ✔ | 5 ✔ | 6 ✔
Arquivos criados/alterados: <lista>
Testes: <comando> -> <resultado>; cobertura dos módulos novos: <x% ou não medida>
Gates: <lista com resultado>
Pendências e riscos: <lista>
Commit sugerido (Conventional Commits, pt-BR): <mensagem>
Próximos passos: /security-review e /code-review antes do commit.
```
