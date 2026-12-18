---
name: dev-pipeline
description: Orquestra a ordem obrigatória de execução das skills para novas features (máquina de estados com quality gates, aplicada por script e hooks, com trilha de auditoria) - perfis feature, express, bugfix e refactor; diagnóstico, desafio do escopo, contrato de API, modelagem limpa, testes primeiro, implementação (incluindo visão computacional) e validação final de testes, arquitetura e segurança. Cada etapa gera um artefato que alimenta a próxima e bloqueia o avanço se o critério falhar. Use para criar ou alterar features com segurança.
argument-hint: "<descrição da feature> [--perfil=feature|express|bugfix|refactor] [--from=<etapa>]"
---

# Dev Pipeline (orquestrador de sequência)

Feature: $ARGUMENTS

Esta skill só controla **ordem, artefatos e gates**. As regras técnicas estão nas skills de cada etapa. Carregue o `SKILL.md` de cada skill **somente ao entrar na etapa** (`.claude/skills/<nome>/SKILL.md` do projeto, senão `~/.claude/skills/<nome>/SKILL.md`). Etapa pulada: não leia a skill.

## Áreas (papéis)
O pedido traz `Papéis: <ids>` (escolhidos no `/sentinela`; sem a linha, pergunte com `python3 $S/papeis.py lista`). Rode `python3 $S/papeis.py resolver "<ids>"` e registre as áreas no `estado.md`. Elas não mudam as etapas do perfil; elas acrescentam a validação da Etapa 6 (`dev_validacao`) e o que observar na Etapa 5 (ex.: Frontend/UI-UX: estados de tela e acessibilidade; DevOps: Dockerfile, CI e configuração por ambiente).

## Perfis
Escolha o perfil pelo pedido (`--perfil=`); sem flag, proponha um na Etapa 1 e confirme com o usuário junto com o escopo. `--skip-grill` equivale a `--perfil=express`.

| Perfil | Etapas | Use para | Diferenças |
|---|---|---|---|
| `feature` (padrão) | 1 2 3 4 5 6 | feature nova ou alteração de comportamento | fluxo completo; 3 é condicional |
| `express` | 1 4 5 6 | feature trivial: 1 ou 2 arquivos, sem contrato público, sem dados novos | spec curto escrito na Etapa 1 |
| `bugfix` | 1 4 5 6 | defeito conhecido | Etapa 1 reproduz o bug e escreve o spec com o comportamento esperado; Etapa 4 só escreve o teste que reproduz o bug (sem modelagem) |
| `refactor` | 1 4 5 6 | mudar estrutura sem mudar comportamento | Etapa 4 escreve testes de caracterização que **passam** antes da mudança (o gate B inverte: verdes, não vermelhos); nada de comportamento novo |

Perfil errado para o pedido (ex.: express em feature com rota nova): pare e proponha outro.

## Regras do fluxo
1. **O estado é do script, não seu.** `$S/estado.py` (rode na raiz do projeto com `python3`) decide a etapa atual e recusa avanço sem gate aprovado ou sem aprovação do usuário. Não edite `estado.json` à mão. Recusa do script: cumpra o que falta; não contorne.
   - Início: `estado.py init <slug> --perfil <p>` (retomar: `estado.py status <slug>`; reabrir: `estado.py init <slug> --from N`).
   - Fim de cada etapa: rode o gate; resultado com `estado.py gate <slug> ok|falhou "<detalhe>"`. Na terceira falha o script marca BLOQUEADA: **pare** e reporte.
   - Etapas 1, 2 e 3: `estado.py pedir-aprovacao <slug> "<o que aprovar>"`, pergunte ao usuário e **espere a resposta**. Depois `estado.py aprovar <slug> "<resumo da resposta>"`. O script só aceita se houve resposta do usuário depois do pedido (registrada por hook). Sem os hooks (instalação manual ou atalho `/sentinela` do Kiro), use `--nao-verificada` **só depois da resposta real do usuário**; isso fica marcado na trilha e deve aparecer no relatório final. Pedido de mudança: ajuste, rode o gate e peça de novo.
   - Avanço: `estado.py avancar <slug>`. Etapa 3 sem HTTP: `estado.py pular <slug> 3 "<motivo>"`.
2. Nunca escreva código do projeto antes da Etapa 4; nas Etapas 1 a 3 escreva só em `.sentinela/<slug>/`. Com o plugin, um hook bloqueia a escrita fora de `.sentinela/` nessas etapas. Código de produção (além de tipos, portas e esqueleto) só na Etapa 5.
3. Etapas condicionais são decididas pelo diagnóstico da Etapa 1, não por suposição.
4. Artefatos ficam em `.sentinela/<slug>/` (slug curto da feature). Sugira ignorar `.sentinela/ativo`, `.sentinela/atual` e `.sentinela/turno-usuario` no `.gitignore`; não edite o `.gitignore` sem perguntar.
5. `.sentinela/<slug>/estado.md` guarda o que o script não guarda: diagnóstico, decisões e pendências. Atualize ao fim de cada etapa.
6. Trilha de auditoria: `.sentinela/audit.jsonl` (só acréscimo) recebe início, gates, pedidos e aprovações, bloqueios de banco e de escrita. Não edite nem apague.
7. Aprendizados: leia `.sentinela/aprendizados.md` na Etapa 1. Quando o usuário corrigir algo num gate de aprovação que valha para outras features, registre (ver regras-comuns, seção Aprendizados).
8. Nunca faça commit; não use comandos git destrutivos.
9. Siga `../sentinela/references/regras-comuns.md`. Sem acesso a banco, nem de teste (seção Banco de dados): persistência só com fakes do repositório ou mocks da sessão/driver. Nada de migrações nem seeds.
10. Scripts dos gates em `../sentinela/scripts/` (chame de `$S`). Ao iniciar: `mkdir -p .sentinela && date +%s > .sentinela/ativo` (liga os bloqueios). Ao terminar ou ficar BLOQUEADA: `rm -f .sentinela/ativo`.

## Etapa 1: Diagnóstico e escopo
- **Skill:** project-orchestrator (com a descrição da feature).
- **Linha de base do contrato** (se o projeto expõe HTTP): localize o contrato versionado (`openapi.yaml/json`). Se o framework gera o schema (FastAPI, NestJS) e ele não é versionado, exporte-o **agora, antes de qualquer mudança**, para `.sentinela/<slug>/contrato-base.json` (sem subir servidor nem acessar banco; ex.: `python -c "import json; from app.main import app; print(json.dumps(app.openapi()))"`). Se exportar exigir banco, registre "não validado (exige banco)".
- **Artefato:** `estado.md` com o diagnóstico, o perfil e as skills selecionadas. Perfis express, bugfix e refactor: também o `spec.md` curto (formato da Etapa 2).
- **Gate:** objetivo, perfil e arquivos afetados confirmados pelo usuário; comandos de teste identificados (ou ausência registrada); git com estado conhecido (`git status`).

## Etapa 2: Desafio da ideia
- **Skill:** grill-me (só no perfil feature).
- **Entrada:** descrição + diagnóstico.
- **Artefato:** `spec.md` com IDs rastreáveis: em Requisitos, `- R1: ...`; em Critérios de aceite, `- CA1 (R1): ...` (um critério pode citar vários requisitos).
- **Gate:** todo requisito tem critério de aceite verificável (cada `R` citado por algum `CA`) e spec aprovado pelo usuário.

## Etapa 3: Contrato de API (condicional: feature expõe ou altera HTTP)
- **Skill:** design-api.
- **Entrada:** `spec.md`.
- **Artefato:** `openapi.yaml`.
- **Gate:** `python3 $S/check-openapi.py .sentinela/<slug>/openapi.yaml` APROVADO (saída 0) e contrato aprovado pelo usuário. Avisos do script: mostre ao usuário junto com a tabela de rotas.
- Se a feature **altera rotas existentes**, diga ao usuário se haverá quebra de contrato para os clientes (campo removido, parâmetro novo obrigatório, tipo alterado). Quebra só com decisão explícita dele, registrada no `spec.md` em "Decisões" como `Quebra de contrato aceita: <MÉTODO> <rota> - <motivo>` (e, em geral, com nova versão da rota).

## Etapa 4: Modelagem (domínio, DTOs, portas) e testes vermelhos
- **Skills:** clean-arch-enforcer (criar só entidades, DTOs, portas e o esqueleto do caso de uso) e, em seguida, backend-tdd `--red`.
- Sem camadas no projeto: crie apenas os tipos e a interface de I/O mínimos no módulo da feature (proporcionalidade).
- **Entrada:** `spec.md`, `openapi.yaml`.
- **Artefato:** arquivos de domínio/aplicação + testes; `testes.md` com uma linha por critério: `| CA1 | tests/test_x.py::test_y | caso |`. Cite o ID (`CA1`) no nome ou na docstring do teste.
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
  - `python3 $S/check-trace.py .sentinela/<slug>` com saída 0 (todo requisito com critério, todo critério com teste existente);
  - `check-imports.sh` com saída 0;
  - nenhum achado CRITICAL ou HIGH de segurança aberto;
  - rotas implementadas conferem com `openapi.yaml` (métodos, status, schemas de erro); se o framework gera o schema (FastAPI, NestJS), exporte-o e rode `check-openapi.py` nele também;
  - **sem quebra de contrato não aceita**: `python3 $S/check-openapi-diff.py <contrato versionado> [base]` ou, com schema gerado, `python3 $S/check-openapi-diff.py <schema exportado agora> --base-arquivo .sentinela/<slug>/contrato-base.json`. Saída 1 só passa se cada rota com QUEBRA tiver `Quebra de contrato aceita` no `spec.md`; mostre os consumidores afetados (`api-consumers.yaml`);
  - nenhum comando bloqueado pelo hook de banco foi contornado;
  - skills de `dev_validacao` das áreas escolhidas (ex.: `frontend-auditor`, `ux-auditor`, `devops-auditor`, `test-coverage-auditor`) rodadas sobre os arquivos da feature, sem CRITICAL ou HIGH aberto.

## Relatório final
```
Feature: <nome>   Perfil: <perfil>   Status: CONCLUÍDA | BLOQUEADA na Etapa N
Etapas: <saída de estado.py status>
Rastreabilidade: <resumo de check-trace.py>
Arquivos criados/alterados: <lista>
Testes: <comando> -> <resultado>; cobertura dos módulos novos: <x% ou não medida>
Gates: <lista com resultado>
Trilha: .sentinela/audit.jsonl (<n> eventos desta feature)
Pendências e riscos: <lista>
Commit sugerido (Conventional Commits, pt-BR): <mensagem>
Próximos passos: /security-review e /code-review antes do commit.
```
