---
name: dev-pipeline
user-invocable: false
description: Orquestra a ordem obrigatória de execução das skills para novas features (máquina de estados com quality gates, aplicada por script e hooks, com trilha de auditoria, revisão independente com artefatos congelados e volta controlada) - perfis feature, express, bugfix, refactor, security-patch, infra e migracao; diagnóstico, desafio do escopo, contrato de API, modelagem limpa, testes primeiro, implementação (incluindo visão computacional) e validação final de testes, arquitetura e segurança. Cada etapa gera um artefato que alimenta a próxima e bloqueia o avanço se o critério falhar. Use para criar ou alterar features com segurança.
argument-hint: "<descrição da feature> [--perfil=feature|express|bugfix|refactor|security-patch|infra|migracao] [--from=<etapa>]"
---

# Dev Pipeline (orquestrador de sequência)

Feature: $ARGUMENTS

Esta skill só controla **ordem, artefatos e gates**. As regras técnicas estão nas skills de cada etapa. Carregue o `SKILL.md` de cada skill **somente ao entrar na etapa** (`.claude/skills/<nome>/SKILL.md` do projeto, senão `~/.claude/skills/<nome>/SKILL.md`). Etapa pulada: não leia a skill.

## Áreas (papéis)
O pedido traz `Papéis: <ids>` (escolhidos no `/sentinela`; sem a linha, pergunte com `python3 $S/papeis.py lista`). Rode `python3 $S/papeis.py resolver "<ids>"` e registre as áreas no `estado.md`. Elas não mudam as etapas do perfil; elas acrescentam a validação da Etapa 6 (`dev_validacao`) e o que observar na Etapa 5 (ex.: Frontend/UI-UX: estados de tela e acessibilidade; DevOps: Dockerfile, CI e configuração por ambiente).

## Perfis
Escolha o perfil pelo pedido (`--perfil=`); sem flag, proponha um na Etapa 1 e confirme com o usuário junto com o escopo. `--skip-grill` equivale a `--perfil=express`.

| Perfil | Etapas | Use para |
|---|---|---|
| `feature` (padrão) | 1 2 3 4 5 6 | feature nova ou alteração de comportamento |
| `express` | 1 4 5 6 | feature trivial: 1 ou 2 arquivos, sem contrato público, sem dados novos |
| `bugfix` | 1 4 5 6 | defeito conhecido |
| `refactor` | 1 4 5 6 | mudar estrutura sem mudar comportamento |
| `security-patch` | 1 4 5 6 | responder a uma vulnerabilidade ou CVE |
| `migracao` | 1 2 4 5 6 | mudança de schema, dados, contrato, protocolo, configuração ou dependência que precisa conviver com a versão antiga |
| `infra` | 1 2 4 5 6 | mudança de infraestrutura (IaC, CI/CD, deploy, observabilidade) |

Depois de escolher o perfil, leia `../sentinela/references/perfis-dev.md`, seção do perfil: o que muda em cada etapa.

Etapas com **revisão independente** (skill `revisor-independente`): feature 3 e 4; infra e migracao 2 e 4; security-patch 4.

**Disciplinas de execução** (`../sentinela/references/disciplinas.md`, até onde ir e quando parar): bugfix → correção cirúrgica; refactor → refatoração segura; feature e express → construção enxuta na Etapa 5; migracao → migração; Etapa 6 de todos → verificar e parar. Ordem dentro da etapa: gate → revisão (`estado.py revisar`) → pedido de aprovação (quando houver) → avançar. Depois da revisão PRONTO os artefatos ficam **congelados** (hook): não edite; mudanças só via `estado.py descongelar` quando o usuário pedir. Revisão com pendências após 3 rodadas exige aprovação do usuário mesmo na etapa 4.

Perfil errado para o pedido (ex.: express em feature com rota nova): pare e proponha outro.

## Regras do fluxo
1. **O estado é do script, não seu.** `$S/estado.py` (rode com `python3` em qualquer pasta do projeto; ele acha a raiz) decide a etapa atual e recusa avanço sem gate aprovado ou sem aprovação do usuário. Não edite `estado.json` à mão. Recusa do script: cumpra o que falta; não contorne.
   - Início: `estado.py init <slug> --perfil <p>` (retomar: `estado.py status <slug>`; reabrir: `estado.py init <slug> --from N`). Com outra feature em andamento o `init` recusa; só com o pedido do usuário use `--substituir`, que pausa a anterior.
   - Etapa 1: registre o comando de teste do projeto com `estado.py config <slug> teste "<comando>"` (`{testes}` vira os testes do `testes.md` na Etapa 4) e, se a feature tem contrato HTTP, `estado.py config <slug> contrato <arquivo versionado> [--base-arquivo .sentinela/<slug>/contrato-base.json]` até a Etapa 3. A partir da Etapa 4 a configuração fica travada.
   - Fim de cada etapa: `estado.py gate <slug> ok` **roda** as verificações da etapa (3: `check-openapi.py`, `check-ameacas.py`; 4: testes novos vermelhos, verdes no perfil refactor; 5 e 6: testes verdes, `check-trace.py`, `check-openapi-diff.py`) e grava comando, saída e hash; o resultado decide. Critério que não é automático e falhou: `estado.py gate <slug> falhou "<detalhe>"`. Verificação impossível no ambiente: `estado.py gate <slug> ok --manual "<motivo>"`, que fica em destaque na trilha e no relatório final. Na terceira falha o script marca BLOQUEADA: **pare** e reporte.
   - Etapas 1, 2 e 3: `estado.py pedir-aprovacao <slug> "<o que aprovar>"`, pergunte ao usuário e **espere a resposta**. Depois `estado.py aprovar <slug> "<resumo da resposta>"`. O script só aceita se houve resposta do usuário depois do pedido (registrada por hook). Sem os hooks (instalação manual ou atalho `/sentinela` do Kiro), use `--nao-verificada` **só depois da resposta real do usuário**; o script só aceita a opção quando o instalador marcou a instalação sem hooks e `.sentinela/turno-usuario` não existe. Fica marcado na trilha, na linha de status e no relatório final. Pedido de mudança: ajuste, rode o gate e peça de novo.
   - Avanço: `estado.py avancar <slug>`. Etapa 3 sem HTTP: `estado.py pular <slug> 3 "<motivo>"`.
   - **Volta controlada**: quando a causa raiz de uma falha está numa etapa anterior (teste da Etapa 6 falha por erro de implementação; a implementação mostra que a modelagem está errada), `estado.py voltar <slug> 5|4 "<causa raiz>"`. No máximo 3 voltas por feature; a quarta bloqueia. Não "conserte" mudando testes ou portas para caber.
   - Linha de status (Claude Code): `estado.py statusline` mostra a feature e a etapa (configuração no README).
2. Nunca escreva código do projeto antes da Etapa 4; nas Etapas 1 a 3 escreva só em `.sentinela/<slug>/`. Com o plugin, um hook bloqueia a escrita fora de `.sentinela/` nessas etapas. Código de produção (além de tipos, portas e esqueleto) só na Etapa 5.
3. Etapas condicionais são decididas pelo diagnóstico da Etapa 1, não por suposição.
4. Artefatos ficam em `.sentinela/<slug>/` (slug curto da feature). Sugira ignorar `.sentinela/ativo`, `.sentinela/atual` e `.sentinela/turno-usuario` no `.gitignore`; não edite o `.gitignore` sem perguntar.
5. `.sentinela/<slug>/estado.md` guarda o que o script não guarda: diagnóstico, decisões e pendências. Atualize ao fim de cada etapa.
6. Trilha de auditoria: `.sentinela/audit.jsonl` (só acréscimo) recebe início, gates, pedidos e aprovações, bloqueios de banco e de escrita. Não edite nem apague.
7. Memória: leia `python3 $S/memoria.py ler` na Etapa 1 (organização, time e projeto; o mais específico vence, exceto `[obrigatório]` da organização). Quando o usuário corrigir algo num gate de aprovação que valha para outras features, proponha a regra e o nível (regras-comuns, seção Memória).
8. Nunca faça commit; não use comandos git destrutivos.
9. Siga `../sentinela/references/regras-comuns.md`. Sem acesso a banco, nem de teste (seção Banco de dados): persistência só com fakes do repositório ou mocks da sessão/driver. Nada de migrações nem seeds.
10. Scripts dos gates em `../sentinela/scripts/` (chame de `$S`). Ao iniciar: `python3 $S/estado.py ativar` (liga os bloqueios). Ao terminar ou ficar BLOQUEADA: `python3 $S/estado.py encerrar`. Arquivos de controle (`ativo`, `atual`, `turno-usuario`, `estado.json`, `audit.jsonl`) só mudam pelos scripts.

## Etapa 1: Diagnóstico e escopo
- **Skill:** project-orchestrator (com a descrição da feature), partindo da **base de conhecimento** (skill `base-de-conhecimento`: `codekb.py status`; atual, leia em vez de explorar; desatualizada, atualize só o que mudou).
- **AI-DLC**: se `python3 $S/ponte-aidlc.py detectar` encontrar intents, use os requisitos aprovados lá (`ponte-aidlc.py requisitos`) como fonte do spec, citando os ids (FR1, NFR2) nos `R`/`RNF`, em vez de reinterrogar o que já foi decidido.
- **Requisitos não funcionais**: perfis feature e infra levantam as metas medíveis (skill `requisitos-nfr`) que mudam a arquitetura.
- **Origem de cada afirmação**: no `estado.md`, seção "Diagnóstico", cada item termina com `[código: arq:linha]`, `[usuário]`, `[aprendizado]`, `[aidlc: id]` ou `[suposição]`. As suposições são mostradas ao usuário junto com o escopo.
- **Linha de base do contrato** (se o projeto expõe HTTP): localize o contrato versionado (`openapi.yaml/json`). Se o framework gera o schema (FastAPI, NestJS) e ele não é versionado, exporte-o **agora, antes de qualquer mudança**, para `.sentinela/<slug>/contrato-base.json` (sem subir servidor nem acessar banco; ex.: `python -c "import json; from app.main import app; print(json.dumps(app.openapi()))"`). Se exportar exigir banco, registre "não validado (exige banco)".
- **Artefato:** `estado.md` com o diagnóstico, o perfil e as skills selecionadas. Perfis express, bugfix e refactor: também o `spec.md` curto (formato da Etapa 2).
- **Gate:** objetivo, perfil e arquivos afetados confirmados pelo usuário; comandos de teste identificados (ou ausência registrada); git com estado conhecido (`git status`).

## Etapa 2: Desafio da ideia
- **Skill:** grill-me (perfil feature), com a varredura de `../sentinela/references/casos-de-canto.md` e os requisitos não funcionais. Perfil infra: desenho de infraestrutura (tabela de perfis).
- **Entrada:** descrição + diagnóstico.
- **Artefato:** `spec.md` com IDs rastreáveis: em Requisitos, `- R1: ...`; em Requisitos não funcionais, `- RNF1: <meta com número>; verificação: CAx`; em Critérios de aceite, `- CA1 (R1): ...` (um critério pode citar vários requisitos).
- **Gate:** `python3 $S/check-trace.py .sentinela/<slug> --spec` com saída 0 (todo `R` com critério; todo `RNF` com número e verificação), casos de canto decididos e spec aprovado pelo usuário.

## Etapa 3: Contrato de API (condicional: feature expõe ou altera HTTP)
- **Skills:** design-api; depois `modelagem-ameacas` (quando a feature tem autenticação, dados sensíveis, uploads, pagamentos, integrações externas ou vários tenants); depois `revisor-independente` no contrato e no modelo de ameaças.
- **Entrada:** `spec.md`.
- **Artefatos:** `openapi.yaml` (cada operação com `x-requisitos`) e, quando aplicável, `ameacas.md`. Mitigações de risco alto viram `R`/`CA` no `spec.md`.
- **Gate:** `python3 $S/check-openapi.py .sentinela/<slug>/openapi.yaml` APROVADO, `python3 $S/check-ameacas.py .sentinela/<slug>` com saída 0 quando há `ameacas.md`, `check-trace.py .sentinela/<slug> --spec` com saída 0 (nenhuma rota sem requisito), revisão independente PRONTO (ou pendências mostradas) e contrato aprovado pelo usuário. Avisos do script: mostre ao usuário junto com a tabela de rotas.
- Se a feature **altera rotas existentes**, diga ao usuário se haverá quebra de contrato para os clientes (campo removido, parâmetro novo obrigatório, tipo alterado). Quebra só com decisão explícita dele, registrada no `spec.md` em "Decisões" como `Quebra de contrato aceita: <MÉTODO> <rota> - <motivo>` (e, em geral, com nova versão da rota).

## Etapa 4: Modelagem (domínio, DTOs, portas) e testes vermelhos
- **Skills:** clean-arch-enforcer (criar só entidades, DTOs, portas e o esqueleto do caso de uso) e, em seguida, backend-tdd `--red`.
- Sem camadas no projeto: crie apenas os tipos e a interface de I/O mínimos no módulo da feature (proporcionalidade).
- **Entrada:** `spec.md`, `openapi.yaml`.
- **Artefato:** arquivos de domínio/aplicação + testes; `testes.md` com uma linha por critério: `| CA1 | tests/test_x.py::test_y | caso |`. Cite o ID (`CA1`) no nome ou na docstring do teste.
- **Gate A:** `bash $S/check-imports.sh <pastas de domínio e aplicação>` com saída 0 (nenhum import de framework, ORM, HTTP, IA ou leitura de ambiente). Saída 3 (projeto sem camadas): passe a pasta do módulo da feature onde ficam os tipos e o caso de uso.
- **Gate B:** testes novos rodam e **falham pelo motivo certo** (comportamento ausente), sem erro de coleta/sintaxe.
- **Revisão independente** da modelagem (fronteiras, direção das dependências, portas mínimas, um teste vermelho por critério) depois dos gates A e B: `estado.py revisar <slug> ...` com os arquivos de domínio, portas e testes.

## Etapa 5: Implementação
- **Skill:** cv-pipeline-architect se o diagnóstico encontrou visão computacional/inferência; senão, implemente adapters, rotas e workers seguindo os padrões do projeto e as regras do clean-arch-enforcer.
- **Disciplina do perfil** (`disciplinas.md`): construção enxuta, correção cirúrgica, refatoração segura ou migração. Pare quando a prova da disciplina passa.
- Implemente nesta ordem: caso de uso → adapters (implementando as portas da Etapa 4) → rotas/workers → composição.
- Não altere portas nem testes da Etapa 4 para "caber" na implementação. Se o design estiver errado: `estado.py voltar <slug> 4 "<causa>"`, explique ao usuário e refaça a modelagem (com nova revisão).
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
  - skills de `dev_validacao` das áreas escolhidas (ex.: `frontend-auditor`, `ux-auditor`, `devops-auditor`, `test-coverage-auditor`) rodadas sobre os arquivos da feature, sem CRITICAL ou HIGH aberto;
  - requisitos aprovados no AI-DLC, se houver: `python3 $S/ponte-aidlc.py cobertura` sem FALHA.
- **Verificar e parar** (`disciplinas.md`): menor conjunto de provas, cada resultado como passou, falhou, indisponível ou bloqueado; depois dos critérios, nada de polimento.
- Falha cuja causa raiz está na implementação ou na modelagem: `estado.py voltar` (não corrija testes para passar).
- **Decisões estruturais** tomadas na feature (contrato novo, quebra de contrato aceita, padrão de integração, armazenamento): proponha registrá-las como ADR (skill `registrar-decisao`), com o consentimento do usuário.

## Relatório final
```
Feature: <nome>   Perfil: <perfil>   Status: CONCLUÍDA | BLOQUEADA na Etapa N
Etapas: <saída de estado.py status>
Rastreabilidade: <resumo de check-trace.py>
Arquivos criados/alterados: <lista>
Testes: <comando> -> <resultado>; cobertura dos módulos novos: <x% ou não medida>
Gates: <lista com resultado; gates manuais em destaque, da linha ATENÇÃO de estado.py relatorio <slug>>
Revisões independentes: <etapa: veredito, rodadas, pendências>
Aprovações NÃO verificadas: <etapas, da linha ATENÇÃO de estado.py relatorio <slug>, ou nenhuma>
Voltas: <n>/3 (<de→para: causa>)
Decisões registradas (ADR): <lista ou nenhuma>
Commit sugerido (não executado): <mensagem no formato de disciplinas.md, seção Mensagem de commit>
Trilha: .sentinela/audit.jsonl (<n> eventos desta feature)
Pendências e riscos: <lista>
Commit sugerido (Conventional Commits, pt-BR): <mensagem>
Próximos passos: /security-review e /code-review antes do commit.
```
