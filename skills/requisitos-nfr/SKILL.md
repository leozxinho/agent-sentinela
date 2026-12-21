---
name: requisitos-nfr
user-invocable: false
description: Requisitos não funcionais com metas medíveis - desempenho, disponibilidade, escala, confiabilidade, segurança, observabilidade, custo e conformidade - escritos como RNF com número (p95 < 300 ms, 99,9% em 30 dias, 200 rps), indicadores e objetivos de serviço (SLI/SLO), orçamento de erro e forma de verificar. Use no diagnóstico e no spec do --dev, no perfil infra, e na auditoria da área Arquiteto ou DevOps quando os requisitos de qualidade são vagos ("rápido", "escalável") ou inexistentes.
argument-hint: "[feature ou serviço]"
---

# Requisitos não funcionais medíveis

Alvo: $ARGUMENTS. "Rápido", "seguro" e "escalável" não são requisitos: não dá para testar nem decidir arquitetura com eles. Sem meta, toda escolha técnica é palpite.

## Passos
1. **Descubra o que já existe**: SLOs documentados, alertas e dashboards no repositório, limites no gateway, contratos com clientes (SLA), requisitos do AI-DLC (`ponte-aidlc.py requisitos`, ids NFR). Não invente números: pergunte ao usuário o que é do mundo dele (volume esperado, SLA prometido, orçamento) e proponha um padrão razoável, marcado como suposição, para o resto.
2. **Escolha só as categorias que mudam decisões** desta feature:

| Categoria | Indicador (SLI) | Meta de exemplo (SLO) |
|---|---|---|
| Latência | proporção de requisições abaixo do limite | p95 < 300 ms e p99 < 1 s em GET /x, 30 dias |
| Disponibilidade | requisições com sucesso / total | 99,9% em 30 dias (orçamento de erro ≈ 43 min) |
| Vazão e escala | requisições ou eventos por segundo | 200 rps sustentados; 5x em pico de 10 min |
| Atualidade dos dados | tempo desde a última sincronização | 99% dos dados com menos de 5 min |
| Correção | respostas que respeitam as invariantes | 0 divergência no fechamento diário |
| Recuperação | RTO / RPO | RTO 1 h, RPO 15 min |
| Segurança e conformidade | controles exigidos | dados pessoais criptografados em repouso; retenção 90 dias |
| Custo | custo por unidade | < R$ 0,01 por requisição |
| Observabilidade | sinais disponíveis | log estruturado com request id; alerta quando o orçamento de erro cai 50% |

3. **Escreva no `spec.md`**, seção "Requisitos não funcionais":
   `- RNF1: p95 < 300 ms em GET /cameras com 50 rps; verificação: CA7` ou `...; verificação: não validado (exige teste de carga em ambiente)`.
   O `check-trace.py` reprova RNF sem número ou sem verificação.
4. **Ligue às decisões**: cada RNF que muda a arquitetura (cache, fila, réplica, índice, paginação, timeout) aparece na modelagem e, se for estrutural, num ADR (skill `registrar-decisao`).
5. **Orçamento de erro** (serviços com SLO de disponibilidade): diga quanto indisponível é aceitável e o que acontece quando ele acaba (congelar features e priorizar confiabilidade).

## Na auditoria
Sem requisitos não funcionais medíveis num serviço em produção: achado de **engenharia** (MEDIUM; HIGH se há SLA com cliente). Metas existem mas nada as mede (sem métrica, sem alerta): achado de observabilidade ligado.

## Regras
- Indicador do ponto de vista do usuário (latência que ele sente), não métrica interna (CPU).
- Meta sem forma de verificar vira "não validado" explícito, nunca omitida.
- Teste de carga não roda contra produção nem contra banco real; o que só ambiente real mede fica "não validado".
