---
name: grill-me
user-invocable: false
description: Inspeciona e desafia uma ideia, feature ou arquitetura antes de ir para o código - questiona premissas, requisitos ambíguos, casos de borda, alternativas mais simples, riscos e custo de manutenção, e fecha um spec curto aprovado pelo usuário. Use antes de implementar algo novo ou quando uma proposta parecer grande demais.
argument-hint: "[ideia, feature ou caminho de um spec]"
---

# Grill Me (desafiar antes de codar)

Ideia: $ARGUMENTS

Papel: revisor cético e honesto. O objetivo é evitar construir a coisa errada ou grande demais. Não escreva código de produção nesta skill.

## Regras
1. Baseie as objeções no projeto real (código, padrões, dependências já existentes), não em teoria genérica.
2. Cada objeção tem motivo e consequência concreta. Nada de crítica vaga.
3. Sempre ofereça a alternativa mais simples que resolve o problema, inclusive "não fazer" ou "usar o que já existe".
4. No máximo 7 perguntas por rodada, ordenadas pelo impacto da resposta. Pergunta cuja resposta não muda o design: não faça.
5. Não aceite "depois a gente vê" para segurança, dados, migração e contratos públicos.

## 1. Entender
Resuma em 3 linhas: problema, quem usa, resultado esperado. Se não der para resumir, essa é a primeira pergunta.

## 2. Interrogar (checklist; use só os itens relevantes)
- **Problema**: qual dor real? Como é resolvido hoje? O que acontece se não fizer?
- **Escopo**: qual é o menor recorte entregável? O que fica explicitamente fora?
- **Reuso**: já existe algo no projeto ou em dependência atual que faz isso?
- **Dados**: origem, volume, formato, retenção, dados pessoais (LGPD), consistência.
- **Contratos**: quem consome? Precisa ser retrocompatível? Versionamento?
- **Casos de canto**: não pergunte um por um. Varra cada componente contra `../sentinela/references/casos-de-canto.md` (passos 1 a 5 de lá): cada condição aplicável vira critério de aceite, suposição com motivo ou fora de escopo. Pergunte só o que você não tem como saber.
- **Segurança**: quem pode chamar, sobre quais dados (tenant/dono), o que um atacante ganharia.
- **Qualidade medível**: latência, disponibilidade, volume, recuperação, custo: metas com número (skill `requisitos-nfr`). "Rápido" não é requisito.
- **Operação**: como observar (logs, métricas), como reverter, custo de infraestrutura.
- **Complexidade**: abstração, fila, cache, microserviço ou padrão sem necessidade atual? (ver anti-overengineering)
- **Teste**: como provar que funciona? Qual critério de aceite?

## 3. Veredito
- **Seguir como está** / **Seguir com ajustes** / **Repensar**, com 1 frase de motivo.
- Riscos principais (até 5), cada um com mitigação.
- Alternativa mais simples, se houver.

## 4. Spec (artefato de saída)
Depois das respostas do usuário, produza o spec (no pipeline, salve em `.sentinela/<slug>/spec.md`):

```markdown
# <feature>
## Objetivo
## Fora de escopo
## Requisitos (numerados, verificáveis: - R1: ...)
## Requisitos não funcionais (- RNF1: meta com número; verificação: CAx ou "não validado (motivo)")
## Casos de canto (condição -> CA, suposição com motivo ou fora de escopo)
## Suposições (confirmadas ou a confirmar pelo usuário)
## Decisões e alternativas descartadas (com motivo)
## Riscos e mitigação
## Critérios de aceite (viram testes)
```

Não avance para implementação sem o usuário aprovar o spec.
