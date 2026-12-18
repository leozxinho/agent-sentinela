# Verificações: DevOps

Catálogo da área. Aplique os itens que valem para o projeto; os demais contam como "não aplicável". A severidade é o padrão: ajuste com a evidência. Achado cita o id (ex.: `ops-014`). Scripts: `$S/<nome>`. Só análise estática: nunca `terraform plan/apply`, `kubectl` contra cluster, `helm install`, `docker push`, deploy nem comando que fale com nuvem, cluster, registry ou banco.

| id | tema | sev | verificação | como detectar |
|---|---|---|---|---|
| ops-001 | Imagem | MEDIUM | Imagem base `latest` ou sem versão | `FROM .*:latest`, `FROM` sem tag |
| ops-002 | Imagem | HIGH | Container roda como root | Dockerfile sem `USER` |
| ops-003 | Imagem | MEDIUM | Ferramentas de build na imagem final (sem multi-stage) | um único `FROM` com compiladores |
| ops-004 | Imagem | MEDIUM | `.dockerignore` ausente ou sem `.git`, `.env`, `node_modules` | arquivo `.dockerignore` |
| ops-005 | Imagem | CRITICAL | Segredo em `ARG`, `ENV` ou `COPY` (fica nas camadas) | Dockerfile |
| ops-006 | Imagem | LOW | Sem `HEALTHCHECK` nem probe equivalente | Dockerfile/manifests |
| ops-007 | Imagem | LOW | Pacotes sem versão e cache do gerenciador não limpo | `apt-get install` sem `--no-install-recommends`/limpeza |
| ops-008 | Imagem | MEDIUM | Processo não recebe sinais (forma shell no `CMD`, sem init) | `CMD npm start` em forma shell |
| ops-009 | Imagem | LOW | Problemas apontados pelo hadolint | `hadolint Dockerfile` se instalado |
| ops-010 | Compose | HIGH | Porta de banco ou cache publicada em todas as interfaces | `ports: - "5432:5432"` |
| ops-011 | Compose | HIGH | Senha real no compose versionado | `environment:` com senhas literais |
| ops-012 | CI | MEDIUM | Workflow sem `permissions` mínimas | `check-workflows.py` |
| ops-013 | CI | MEDIUM | Action de terceiros sem SHA fixo | `check-workflows.py` |
| ops-014 | CI | CRITICAL | `pull_request_target`/`workflow_run` com checkout do código do PR | `check-workflows.py` |
| ops-015 | CI | CRITICAL | `${{ github.event.* }}` interpolado em `run:` (injeção de script) | `check-workflows.py` |
| ops-016 | CI | HIGH | Segredo impresso em log (`echo $SECRET`, `set -x`) | scripts do CI |
| ops-017 | CI | MEDIUM | Deploy sem lint e testes antes | ordem de jobs (`needs:`) |
| ops-018 | CI | LOW | Sem cache de dependências | `actions/cache`, `setup-*` com `cache:` |
| ops-019 | CI | LOW | Sem `concurrency` (deploys simultâneos da mesma branch) | workflows de deploy |
| ops-020 | CI | LOW | Jobs sem `timeout-minutes` | workflows |
| ops-021 | CI | HIGH | Chaves de nuvem de longa duração em vez de OIDC | `AWS_ACCESS_KEY_ID` em secrets do CI |
| ops-022 | CI | HIGH | Deploy de produção sem ambiente protegido ou aprovação | `environment:` nos jobs de produção |
| ops-023 | CI | MEDIUM | Artefato ou cache com dados sensíveis | `upload-artifact` de pastas com `.env` |
| ops-024 | Segredos | CRITICAL | Segredo versionado no estado atual | `check-secrets.py` |
| ops-025 | Segredos | HIGH | `.env` de ambiente versionado | `check-secrets.py`, `git ls-files` |
| ops-026 | Segredos | MEDIUM | Sem gerenciador de segredos nem processo de rotação | docs e config de deploy |
| ops-027 | Segredos | HIGH | Segredo no histórico do git | `gitleaks detect` se instalado |
| ops-028 | Dependências | MEDIUM | Sem lockfile versionado | `git ls-files` |
| ops-029 | Dependências | LOW | Sem atualização automática de dependências | `dependabot.yml`, `renovate.json` |
| ops-030 | Dependências | MEDIUM | Sem verificação de vulnerabilidades no CI | `npm audit`, `pip-audit`, `osv-scanner` |
| ops-031 | Dependências | MEDIUM | Imagem sem varredura de vulnerabilidades ou sem SBOM | `trivy image`, `syft` no CI |
| ops-032 | Dependências | HIGH | `curl \| bash` ou script remoto sem verificação no build | grep `curl .*\| *(ba)?sh` |
| ops-033 | IaC | HIGH | State do Terraform local ou sem lock e criptografia | bloco `backend` |
| ops-034 | IaC | CRITICAL | Bucket ou banco com acesso público | `acl = "public-read"`, `publicly_accessible = true` |
| ops-035 | IaC | HIGH | Porta administrativa aberta para `0.0.0.0/0` | security groups/firewall |
| ops-036 | IaC | HIGH | Armazenamento sem criptografia em repouso | `encrypted = false`, sem `kms_key` |
| ops-037 | IaC | LOW | Versões de providers e módulos soltas | `required_providers` sem versão |
| ops-038 | IaC | MEDIUM | Achados de checkov, tfsec ou tflint | ferramentas se instaladas |
| ops-039 | IaC | LOW | Recursos sem tags de dono e ambiente | `tags` |
| ops-040 | Kubernetes | MEDIUM | Sem `resources.requests/limits` | manifests, `kube-linter` |
| ops-041 | Kubernetes | MEDIUM | Sem `readinessProbe`/`livenessProbe` | manifests |
| ops-042 | Kubernetes | HIGH | `securityContext` permissivo (`privileged`, root, FS gravável) | manifests |
| ops-043 | Kubernetes | MEDIUM | Imagem com tag móvel | `image: .*:latest` |
| ops-044 | Kubernetes | HIGH | Segredo em `ConfigMap` ou literal no manifest | manifests, `values.yaml` |
| ops-045 | Kubernetes | MEDIUM | Serviço crítico com 1 réplica e sem `PodDisruptionBudget` | manifests |
| ops-046 | Kubernetes | LOW | Sem `NetworkPolicy` (todo pod fala com todo pod) | manifests |
| ops-047 | Entrega | HIGH | Sem estratégia de deploy e rollback documentada ou automatizada | docs, pipeline |
| ops-048 | Entrega | HIGH | Migração incompatível com a versão anterior durante o deploy | arquivos de migração (sem executar) |
| ops-049 | Entrega | HIGH | Backup sem procedimento de restauração documentado e testado | docs de operação (não executar) |
| ops-050 | Entrega | MEDIUM | Serviço sem alertas nem runbook para falhas comuns | config de alertas, `docs/runbooks` |
