# Perfis do `--dev`: o que muda em cada etapa

Lido pelo dev-pipeline depois que o perfil é escolhido (Etapa 1). Etapas fora do perfil não rodam.

## `feature` (padrão) (1 2 3 4 5 6)
Para: feature nova ou alteração de comportamento.
Fluxo completo; 3 é condicional.

## `express` (1 4 5 6)
Para: feature trivial: 1 ou 2 arquivos, sem contrato público, sem dados novos.
Spec curto escrito na Etapa 1.

## `bugfix` (1 4 5 6)
Para: defeito conhecido.
Etapa 1 reproduz o bug e escreve o spec com o comportamento esperado; Etapa 4 só escreve o teste que reproduz o bug (sem modelagem).

## `refactor` (1 4 5 6)
Para: mudar estrutura sem mudar comportamento.
Etapa 4 escreve testes de caracterização que **passam** antes da mudança (o gate B inverte: verdes, não vermelhos); nada de comportamento novo.

## `security-patch` (1 4 5 6)
Para: responder a uma vulnerabilidade ou CVE.
Etapa 1: entender o código afetado, a ameaça (STRIDE só do fluxo afetado, skill `modelagem-ameacas`) e o que o patch precisa garantir; Etapa 4: teste que reproduz a exploração (vermelho) + revisão independente; Etapa 6: `security-auditor` no fluxo inteiro, não só no diff.

## `migracao` (1 2 4 5 6)
Para: mudança de schema, dados, contrato, protocolo, configuração ou dependência que precisa conviver com a versão antiga.
Etapa 1 mapeia leitores, escritores, forma dos dados e janela de compatibilidade; Etapa 2 é o **plano de migração** (`migracao.md`, modelo em `disciplinas.md`) com gate `check-migracao.py .sentinela/<slug>` e revisão independente; Etapa 4: testes dos caminhos antigo e novo com fakes; contração destrutiva só com pedido explícito, em outra execução; nunca roda migração contra banco.

## `infra` (1 2 4 5 6)
Para: mudança de infraestrutura (IaC, CI/CD, deploy, observabilidade).
Etapa 2 é o **desenho de infraestrutura** (skills `requisitos-nfr` e `revisao-well-architected`; rollback e RTO/RPO) com revisão independente; Etapa 4: testes de política e validação estática (`terraform validate`, `checkov`, `check-workflows.py`, nada aplicado); Etapa 6: `devops-auditor`.
