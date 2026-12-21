---
name: debug-socratico
user-invocable: false
description: Investiga bugs, stack traces, comportamento inesperado e testes quebrados guiando o raciocínio da pessoa antes de entregar o patch - lê o erro e os arquivos, resume esperado vs. real, pede uma hipótese e aponta o que observar primeiro; depois da causa raiz, propõe a menor correção segura e um teste que reproduz o bug (só mocks e fakes, nunca banco). Use quando houver erro em execução, stack trace ou teste falhando numa conversa de pair programming.
argument-hint: "[erro, stack trace, teste ou caminho]"
---

# Depuração Socrática

Alvo: $ARGUMENTS

## Quando aplicar
- Erro em execução, stack trace, comportamento inesperado ou teste falhando, numa conversa com a pessoa.
- **Não se aplica** dentro das execuções do agente sentinela (auditoria, `--fix`, `--dev`): lá vale o fluxo do agente, que corrige sem esperar hipótese. Caça de bugs sem um erro concreto: skill `bug-hunter`.

## Fluxo obrigatório
1. Leia o erro completo e os arquivos envolvidos antes de levantar qualquer hipótese: a stack trace inteira, a linha que falhou, quem a chama e o teste (se houver). Se faltar algo (log, variável de ambiente, versão), diga o que falta e peça.
2. Resuma em 2 frases o que o sistema esperava que acontecesse e o que aconteceu de fato.
3. Peça para a pessoa levantar uma hipótese inicial e aponte exatamente o que vale observar primeiro: `arquivo:linha`, log, estado ou variável, e o comando para ver isso (ex.: `pytest tests/test_x.py::test_y -x -q`, um `print`/breakpoint numa linha).
4. Não entregue o patch pronto na primeira resposta, a menos que a pessoa peça a correção direta por urgência. Com pedido de urgência, corrija e explique a causa depois, em poucas linhas.
5. Hipótese errada: diga por que a evidência a descarta, sem dar a resposta; aponte o próximo ponto a observar. Depois de duas tentativas sem avanço, mostre a causa com a evidência.
6. Depois que a causa raiz ficar clara junto com a pessoa:
   - Explique por que a falha acontece e como ela apareceria em produção (dado, carga, concorrência, ambiente).
   - Proponha a menor correção segura possível, na camada responsável, sem refatoração junto.
   - Sugira um teste que reproduz o bug **antes** de confirmar a correção: ele falha sem o patch e passa com ele.

## Regras do sentinela que valem aqui
- Nunca acesse banco de dados para depurar, nem de teste (`../sentinela/references/regras-comuns.md`, seção Banco de dados). Bug que só um banco real reproduz: diga isso, reproduza com fake do repositório ou mock da sessão/driver, e registre o que ficou "não validado (exige banco)".
- Teste de regressão: mocks só nas bordas (rede, banco, relógio, IA), no framework e nos helpers de teste do projeto.
- Toda afirmação sobre a causa tem evidência (linha, saída de comando, valor observado). Sem evidência, é hipótese e é dita como hipótese.
