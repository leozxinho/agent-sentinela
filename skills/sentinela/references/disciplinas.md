# Disciplinas de execução

Adaptado das skills de fluxo do Caveman (github.com/JuliusBrussee/caveman, Apache-2.0; `migration`, `verify-and-stop`, `surgical-patch`, `safe-refactor`, `lean-build`, `caveman-commit`), reescritas para o `--dev` do sentinela. Créditos em `NOTICE`.

Cada disciplina diz **até onde ir e quando parar**. O dev-pipeline indica qual vale em cada perfil e etapa. Todas mantêm as regras do sentinela: arquitetura e engenharia antes de código, nunca acessar banco.

## Correção cirúrgica (perfil `bugfix`, etapas 4 e 5)
- Reproduza a falha primeiro (teste vermelho na etapa 4). Sem reprodução barata, registre a evidência mais forte disponível (stack trace, log, entrada que dispara).
- Siga o sintoma até o **mecanismo responsável**; corrija na camada mais estreita que é dona do comportamento errado, não onde o sintoma aparece.
- Preserve o comportamento não relacionado e as mudanças que o usuário já tinha na árvore.
- Nada de limpeza, renomeação ou abstração fora da correção. Viu outro problema? Anote no relatório final.
- Prova: o teste que reproduz passa e o gate mais próximo (testes do módulo afetado) continua verde. **Pare aí.**
- Se a causa raiz for estrutural (o bug volta em outro lugar com a mesma causa), não remende: diga ao usuário e proponha o perfil `refactor` ou `feature` depois.

## Refatoração segura (perfil `refactor`, etapas 4 e 5)
- Defina a **fronteira de preservação** (o que não pode mudar: interface pública, comportamento em falha, ordem, compatibilidade) e a prova antes de mexer: testes de caracterização verdes na etapa 4.
- Mudança de comportamento fica fora da refatoração. Achou um bug? Registre; corrigir é outra feature.
- Mova **uma fronteira de responsabilidade por vez**; cada estado intermediário compila e passa nos testes.
- Não acrescente dependência nem configuração sem necessidade de correção.
- Prova: os mesmos testes de caracterização, sem alteração, passam depois. **Pare** quando o comportamento bate e a estrutura pedida foi alcançada.

## Construção enxuta (perfis `feature` e `express`, etapa 5)
- O resultado é um **caminho completo e estreito**: do ponto de entrada às camadas donas das invariantes, sem forçar tudo num arquivo nem num remendo local.
- Reaproveite a costura que já existe. Refatore só quando remendar duplicaria comportamento, enfraqueceria a responsabilidade de alguém ou esconderia a causa.
- Omita modos, provedores, configurações, pontos de extensão e acabamento que nenhum critério de aceite pede (anti-overengineering).
- Superfície nova (dependência, serviço, configuração, migração) só quando o ciclo de vida ou um critério exige; diga o custo dessa escolha ao usuário.
- Exercite o caminho, rode a prova focada. **Pare** quando os critérios passam; relate só as omissões que importam e o que as dispararia.

## Migração (perfil `migracao`)
- **Mapeie antes de editar** (etapa 1): quem lê e quem escreve o que muda, a forma atual dos dados, a janela de compatibilidade (quanto tempo versões antiga e nova convivem) e o dono de cada parte.
- **Plano** (etapa 2, `migracao.md`): caminho de ida e de **volta** (rollback); sequência **expandir → migrar → verificar → contrair**; o que acontece com dado escrito durante a transição; como saber se falhou no meio. Gate: `check-migracao.py .sentinela/<slug>`. Modelo:
  ```markdown
  # Migração: <o que muda>
  ## O que muda e quem usa        leitores, escritores, forma atual dos dados, dono
  ## Janela de compatibilidade    quanto tempo antigo e novo convivem
  ## Sequência                    1. expandir 2. migrar 3. verificar 4. contrair (o que acontece em cada um)
  ## Volta (rollback)             como desfazer cada estágio
  ## Falha no meio                idempotência, como detectar, como retomar
  ## Contração                    passo destrutivo separado, só com pedido explícito do usuário
  ## Verificação                  testes por estágio; o que fica "não validado (exige banco)"
  ```
- Preserve os dados existentes. Passo destrutivo (remover coluna, campo, rota, tópico) é **separado e autorizado à parte**, nunca implícito: a contração só roda com pedido explícito do usuário, em outra execução.
- Operação com versões misturadas é segura: o código novo lê o formato antigo e o antigo tolera o novo durante a janela.
- Retentativas idempotentes; falha parcial visível (log, contagem, marcador de progresso).
- Prova: caminhos antigo e novo testados nos estágios da transição, **com fakes e fixtures**. O sentinela **nunca roda migração contra banco**, nem de teste: escreve o script e os testes; aplicar é com o usuário, e o que só o banco valida fica "não validado (exige banco)".
- **Pare** quando o estágio pedido passa; não avance para a contração por conta própria.

## Verificar e parar (etapa 6, todos os perfis; e qualquer pedido só de validação)
- Traduza os critérios de aceite no **menor conjunto de provas suficiente**.
- Reaproveite resultados ainda válidos para o mesmo estado do repositório (mesmo commit e árvore).
- Rode as verificações focadas antes dos gates amplos.
- Distinga exatamente: **passou**, **falhou**, **indisponível** (ferramenta ausente) e **bloqueado** (exige banco, rede, credencial).
- Não edite código do produto, a menos que o pedido inclua correção (no `--dev`, falha volta pela `estado.py voltar`).
- Depois que os critérios passam: nada de polimento, limpeza ou testes não relacionados. **Pare** e relate comandos, resultados e risco não resolvido.

## Mensagem de commit (fim do `--dev`, quando o usuário pedir para commitar)
- Formato Conventional Commits: `<tipo>(<escopo>): <resumo no imperativo>`; tipos `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `chore`, `build`, `ci`, `revert`. Siga a língua e o estilo do histórico do projeto (`git log --oneline -10`).
- Assunto com até 72 caracteres, sem ponto final. Corpo só quando o porquê não é óbvio: **por que**, não o quê.
- Corpo obrigatório em: quebra de contrato (`BREAKING CHANGE:` com o que o cliente precisa fazer), correção de segurança, migração de dados, revert.
- Cite requisitos (`R1`, `CA2`) e ADRs quando ajudarem quem vier depois. Nada de "este commit faz X".
- O sentinela só propõe a mensagem; commitar continua sendo decisão do usuário.
