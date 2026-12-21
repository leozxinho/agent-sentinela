---
name: devops-auditor
user-invocable: false
description: Audita entrega e infraestrutura pelo código - Dockerfile e imagens, compose, pipelines de CI/CD (permissões, segredos, actions fixadas, pull_request_target), IaC (Terraform, Kubernetes, Helm), configuração por ambiente, deploy e rollback - usando hadolint, actionlint, trivy, checkov, tflint ou kube-linter só se já instalados, sem subir nada nem tocar em nuvem ou cluster. Use antes de produção, ao mexer em pipeline ou infraestrutura, ou após incidente de deploy.
argument-hint: "[caminho opcional, ex.: .github/workflows, infra/]"
---

# DevOps Auditor

Alvo: $ARGUMENTS (se vazio, todo o repositório). Siga `../sentinela/references/regras-comuns.md`.

Fronteira: logs, métricas, health checks e resiliência são `observability-auditor` (referencie); vulnerabilidade no código da aplicação é `security-auditor`. Aqui: **o que vai para produção é construído, configurado e entregue de forma segura e reversível?**

## Proibido (vale mesmo com ferramenta instalada)
Nunca rode `terraform plan/apply`, `pulumi up`, `kubectl` contra cluster, `helm install/upgrade`, `docker compose up`, `docker push`, deploy ou qualquer comando que fale com nuvem, cluster ou registry. Só análise estática dos arquivos. O que exigir ambiente real: "não validado (exige ambiente)".

## Proporcionalidade
Sem Dockerfile, pipeline nem IaC: etapa pulada. Projeto pessoal com um workflow simples: só segredos, permissões e actions fixadas.

## Ferramentas (só se já existirem; nunca instale sem perguntar)
`hadolint Dockerfile`, `actionlint`, `shellcheck` nos scripts de CI, `trivy config .`, `checkov -d .`, `tflint`, `kube-linter lint <dir>`, `helm lint`. Sem elas, siga o checklist manualmente e diga que a ferramenta não estava disponível.

## Checklist

**Imagens (Dockerfile)**
- [ ] Imagem base com versão fixa (tag específica ou digest), não `latest`; base mínima (`-slim`, distroless, alpine quando compatível).
- [ ] Multi-stage: ferramentas de build fora da imagem final; `.dockerignore` excluindo `.git`, `.env`, `node_modules`, testes.
- [ ] Processo roda como usuário não-root (`USER`); sem segredo em `ARG`/`ENV`/`COPY` (vai para as camadas).
- [ ] Ordem de camadas aproveita cache (dependências antes do código); `HEALTHCHECK` ou probe equivalente no orquestrador.

**CI/CD**
- [ ] `permissions` mínimas no workflow (padrão `contents: read`); token com escrita só no job que precisa.
- [ ] Actions de terceiros fixadas por SHA (ou ao menos tag de versão), não `@main`.
- [ ] `pull_request_target` ou `workflow_run` com checkout do código do PR: execução de código não confiável com segredos (CRITICAL).
- [ ] Segredos só via secret store; nada de `echo $SECRET`, `set -x` com segredo ou segredo em artefato; `${{ github.event.* }}` interpolado direto em `run:` (injeção de script).
- [ ] Pipeline roda lint e testes antes do deploy; deploy de produção com aprovação/ambiente protegido; cache e artefatos sem dados sensíveis.

**Infraestrutura como código**
- [ ] Terraform: state remoto com lock e criptografia; sem segredo em `.tf`/`.tfvars` versionado; buckets e bancos sem acesso público; security groups sem `0.0.0.0/0` em portas administrativas; versões de providers fixadas.
- [ ] Kubernetes/Helm: `resources.requests/limits`, `readinessProbe`/`livenessProbe`, `securityContext` (`runAsNonRoot`, `readOnlyRootFilesystem`, sem `privileged`), imagem com tag fixa, segredos via `Secret`/gerenciador externo, `PodDisruptionBudget` e réplicas > 1 para serviço crítico.

**Configuração e entrega**
- [ ] Configuração por variável de ambiente (12-factor), validada na inicialização; `.env` fora do Git e `.env.example` atualizado.
- [ ] Deploy reversível: estratégia (rolling, blue-green, canário) e rollback documentados ou automatizados; migrações compatíveis com a versão anterior durante o deploy (expand/contract).
- [ ] Dependências com lockfile versionado e verificação de vulnerabilidades no CI (Dependabot, Renovate, `npm audit`, `pip-audit`), se o projeto já usa.

## Validação
Análise estática dos arquivos e saída das ferramentas instaladas. Nada de build de imagem, subir container, aplicar IaC ou acessar banco.

## Relatório
Use a tabela única do sentinela (área **DevOps**). Para cada achado: arquivo e linha, o risco concreto (vazamento de segredo, execução de código do PR, deploy irreversível, container root), a correção mínima (trecho de YAML/Dockerfile) e como verificar (ferramenta ou teste do pipeline).
