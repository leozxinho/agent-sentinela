# Relatório final do sentinela

Carregado pelo agente no fim da auditoria. **Não escreva o markdown à mão**: grave os dados em `.sentinela/auditoria.json` (ponto de partida: `python3 $S/relatorio.py schema`) e rode `python3 $S/relatorio.py montar .sentinela/auditoria.json`. O script valida, calcula a nota geral, as contagens, a linha "fora das áreas", a evolução e o `.achados.json`, e escreve o relatório neste formato. JSON reprovado: corrija os problemas listados e rode de novo. As seções abaixo dizem o que cada campo do JSON precisa conter.

## 1. Resumo executivo
- Projeto, stack, modo (completo ou incremental com a base), **áreas escolhidas** e etapas executadas, puladas (com motivo) e fora das áreas escolhidas.
- **Visão estrutural** (3 a 5 linhas, sempre): camadas e acoplamento, contratos, dados e consistência, escala e pontos únicos de falha.
- **Nota geral (0 a 10)** e nota por área executada, cada uma com uma frase de justificativa. Na média da nota geral, Arquitetura, Simplicidade, Testes e Observabilidade pesam o dobro.
  Regressão · Bugs · Segurança · API · Testes · Performance · Observabilidade · Simplicidade · Arquitetura · Frontend · SEO · UX · DevOps (só as executadas).
- Critério: 9 a 10 pronto para produção; 7 a 8 bom com ajustes; 5 a 6 riscos relevantes; abaixo de 5 não recomendado para produção. Qualquer CRITICAL aberto limita a nota geral a 6.
- **Evolução**: comparação com o relatório anterior do mesmo modo (ver regras-comuns, seção Histórico).
- Achados ignorados por `.sentinela/ignore.yml`: quantidade e entradas vencidas.

## 2. Achados
**2a. Arquitetura e engenharia** (primeiro), ordenados por criticidade e depois por impacto:
`# | Criticidade | Nível | Área | Problema (causa) | Evidência (arquivos, ocorrências) | Impacto | Direção da correção | Como provar`

**2b. Código**, ordenados por criticidade e depois por impacto × esforço:
`# | Criticidade | Área | Confirmado/Risco | Arquivo:linha / função | Problema | Impacto | Correção sugerida | Teste recomendado`

CRITICAL de código explorável aparece também numa linha "Corrigir já" acima das tabelas.

## 3. Vitórias rápidas
Até 5 correções de menor esforço e maior ganho.

## 4. Melhorias de arquitetura para decisão do usuário
Antes de apresentar, passe as propostas pela skill `revisor-independente` (checklist "Proposta de arquitetura"); NÃO PRONTO, ajuste; pendências após 3 rodadas, mostre-as junto. Se o usuário escolher uma, ofereça registrá-la como ADR (skill `registrar-decisao`), contradizendo ADR aceito só com `--substitui`.
Só quando `propostas_arquitetura` for verdadeiro (papel Arquiteto escolhido); senão, omita a seção e diga numa linha que as propostas vêm com a área Arquiteto. Apresente **no máximo 2 propostas**, as de maior impacto (no modo incremental, só se a mudança introduziu o problema). Para cada uma:
- **Problema atual**, com evidência (arquivos, imports, fluxo).
- **Proposta**: exemplo concreto curto (antes → depois, estrutura de pastas ou trecho de código).
- **Benefício** esperado e **custo/risco** da migração.
- **Esforço**: baixo, médio ou alto, e se dá para fazer de forma incremental.

Feche com **"Minha recomendação"**: qual das duas fazer primeiro (ou nenhuma, se a arquitetura atual for adequada), em 2 ou 3 frases e com o motivo.
Termine perguntando ao usuário qual proposta ele quer seguir. **Não implemente nenhuma delas sem a resposta.**

## 5. Conclusão
- O que foi validado (testes executados, scripts e ferramentas rodados).
- O que não foi possível validar e por quê (inclua tudo que "exige banco").
- Riscos restantes.
- Eficiência: etapas executadas e puladas, número aproximado de arquivos lidos e execuções da suíte. Não invente métricas de tokens; se a plataforma não informar, diga que não há medição.
- Próximos passos: `/security-review` antes do commit e `/code-review` após correções.

## Salvar e encerrar
Rode `python3 $S/relatorio.py montar .sentinela/auditoria.json` até APROVADO e informe o caminho impresso (ele já registra o evento `auditoria` na trilha e grava o `.achados.json`; o guardião confere o resultado). Depois, `python3 $S/estado.py encerrar` (confere o relatório e só então desliga o sentinela).

Se o usuário apontar um falso positivo ou um padrão do projeto que a auditoria não conhecia, proponha o registro na memória, dizendo o nível (projeto, time ou organização; regras-comuns, seção Memória).

