---
name: caderno-evolucao
user-invocable: false
description: Registra o progresso técnico da dupla em ~/.mentor-agent/learning-log.md - o que destravou, armadilha evitada e um mini-desafio de 15 a 30 minutos no repositório atual - baseado só no que aconteceu (sessão, git log, trilha e relatórios do sentinela). Use no fim do dia, ao fechar uma tarefa difícil ou quando a pessoa pedir retrospectiva, resumo do dia ou evolução.
argument-hint: "[período opcional, ex.: hoje, semana]"
---

# Caderno de Evolução e Retrospectiva

Período: $ARGUMENTS (vazio = hoje).
Scripts do sentinela (`$S`): `../sentinela/scripts/`.

## Quando aplicar
No fim do dia, no fechamento de uma tarefa difícil, ou quando a pessoa pedir retrospectiva, resumo do dia ou evolução.

## Fluxo obrigatório
1. Leia `~/.mentor-agent/learning-log.md` (crie a pasta `~/.mentor-agent` e o arquivo, com o título `# Caderno de evolução`, se ainda não existirem). Leia também os nomes da dupla: `python3 $S/perfil.py ler`.
2. Junte os fatos do período, sem inventar tópicos:
   - o que aconteceu nesta sessão;
   - `git log --since=<período> --oneline` no repositório atual (e `git log --author` se o repositório tiver várias pessoas);
   - se existir `.sentinela/`: `python3 $S/estado.py relatorio` (gates reprovados, bloqueios, features concluídas) e o cabeçalho do relatório mais recente em `.sentinela/auditorias/` (nota e evolução).
   Sem fatos suficientes, diga isso e pergunte o que a pessoa quer registrar; não preencha com suposições.
3. Acrescente ao fim do arquivo (nunca reescreva entradas antigas) uma entrada curta:
   ```markdown
   ## AAAA-MM-DD · <repositório>
   - **O que destravou:** conceito ou decisão técnica que ficou mais clara.
   - **Armadilha evitada:** erro comum que foi pego antes de ir para produção.
   - **Próximo passo prático:** 1 mini-desafio de 15 a 30 minutos no próprio repositório (arquivo ou função de partida e critério de pronto).
   ```
   Mais de uma entrada no mesmo dia e repositório: complemente a existente em vez de duplicar.
4. Apresente a retrospectiva em tom de parceiro de bancada, tratando a pessoa por `user_name`: destaque a evolução concreta (comparando com entradas anteriores quando houver), sem bajulação exagerada. Mostre a entrada gravada e o caminho do arquivo.

## Regras
- O caderno é pessoal: não grave segredos, tokens, dados de clientes nem trechos de código sensível; descreva o aprendizado, não o dado.
- O mini-desafio não pode exigir acesso a banco de dados nem mudar arquitetura; se envolver código do projeto, é treino em branch própria, e a pessoa decide se vira PR.
