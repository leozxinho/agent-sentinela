---
name: revisao-well-architected
user-invocable: false
description: Revisão de arquitetura pelos 6 pilares do AWS Well-Architected (excelência operacional, segurança, confiabilidade, eficiência de performance, otimização de custos e sustentabilidade), aplicada a qualquer nuvem ou on-premises a partir do código, IaC, pipelines e documentação - riscos altos e médios por pilar, com evidência e melhoria priorizada. Use na auditoria da área Arquiteto ou DevOps, antes de ir para produção, ou ao desenhar infraestrutura no perfil infra do --dev.
argument-hint: "[serviço, pasta de infra ou escopo]"
---

# Revisão Well-Architected

Escopo: $ARGUMENTS. Lente da AWS, válida para qualquer plataforma: troque os nomes de serviço pelos equivalentes do projeto. **Só análise estática**: nunca `terraform plan/apply`, `kubectl`, chamadas a conta de nuvem ou banco. O que exigir ambiente real: "não validado (exige ambiente)".

## Proporcionalidade
Biblioteca, CLI ou script local: revisão não aplicável. Protótipo: só segurança e confiabilidade.

## Pilares e perguntas
Para cada pergunta: evidência no repositório (arquivo, manifest, workflow, doc) ou "sem evidência".

**1. Excelência operacional**: deploy automatizado e reversível (rollback testado)? Mudanças pequenas e frequentes? Runbooks para falhas comuns? Observabilidade que responde "o que quebrou e para quem"? Infraestrutura como código, sem passos manuais?

**2. Segurança**: identidade com menor privilégio (papéis, OIDC no CI em vez de chave longa)? Rastreabilidade (logs de auditoria)? Proteção em todas as camadas (rede, borda, aplicação)? Dados classificados e criptografados em trânsito e em repouso? Segredos em gerenciador, com rotação? Preparação para incidente?

**3. Confiabilidade**: sem ponto único de falha (réplicas, múltiplas zonas)? Recuperação automática (health checks, reinício, escala)? Limites e cotas conhecidos? Backups com restauração testada e RTO/RPO definidos? Dependências com timeout, retry com backoff e degradação?

**4. Eficiência de performance**: recursos dimensionados por medição, não por chute? Cache onde a leitura domina? Processamento pesado fora do caminho síncrono? Escala horizontal possível (sem estado em memória)? Metas de latência (RNF) definidas?

**5. Otimização de custos**: recursos ociosos ou superdimensionados? Escala até zero onde cabe? Ambientes de teste desligáveis? Tags de dono e custo? Chamadas pagas (LLM, APIs) com limite e cache?

**6. Sustentabilidade**: uso eficiente de computação (sem polling desnecessário, jobs agendados com propósito)? Retenção de dados e logs com prazo? Regiões e instâncias eficientes quando há escolha?

## Classificação
- **Risco alto (HRI)**: pode causar indisponibilidade, perda de dados, vazamento ou custo descontrolado. Vira achado de **arquitetura** HIGH (CRITICAL se explorável ou com perda de dados já possível).
- **Risco médio (MRI)**: degrada operação ou custo, sem dano imediato. Achado MEDIUM.
- Pergunta sem evidência e sem risco claro: liste como "a confirmar com o time", não como achado.

## Relatório
Tabela por pilar: `Pilar | Riscos altos | Riscos médios | Principal melhoria`. Depois, as melhorias priorizadas (no máximo 5), cada uma com evidência, impacto e esforço. Melhorias estruturais alimentam a seção 4 do relatório (propostas) e, se escolhidas, viram ADR (skill `registrar-decisao`). Referencie os itens do catálogo (`ops-0xx`, `arq-0xx`) em vez de repetir.
