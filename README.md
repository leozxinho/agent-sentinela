# sentinela

Agente e skills para o Claude Code e o Kiro. Audita a qualidade de qualquer projeto e implementa features por um pipeline com gates. **Não acessa banco de dados**: os testes usam só mocks e fakes, e um hook bloqueia os comandos de banco enquanto ele está ativo.

## Para que serve

Assistentes de código com IA escrevem rápido, mas sozinhos tendem a pular etapas: mudam código sem entender o impacto, dizem que "funciona" sem prova, quebram contratos de API sem perceber e, às vezes, encostam no banco de dados para testar. O sentinela é uma **equipe de engenharia de qualidade dentro do assistente**: dá a ele um método, ferramentas determinísticas e travas para que o trabalho saia revisado, testado e rastreável.

Ele faz três coisas:

1. **Audita o projeto** (`/sentinela`, `/sentinela --diff`). Revisa o código como uma equipe sênior: regressões, bugs, segurança, API e contrato, testes, performance, observabilidade, simplicidade, arquitetura, frontend, SEO, UX e infraestrutura. Você escolhe as áreas que importam (Engenheiro, Arquiteto, Backend, Frontend, UI/UX, QA, DevOps) e recebe um relatório com nota de 0 a 10 por área, achados com `arquivo:linha` e criticidade, vitórias rápidas, evolução em relação à auditoria anterior e até duas propostas de arquitetura para você decidir. Com `--fix`, corrige os achados graves, sempre com um teste antes.
2. **Desenvolve features com segurança** (`/sentinela --dev`). Conduz a feature por um pipeline com gates: diagnóstico, desafio da ideia, contrato de API, modelagem com testes que falham primeiro, implementação e validação final. Quem decide se pode avançar é um script (`estado.py`), não o modelo: o gate roda as verificações da etapa (contrato, modelo de ameaças, testes vermelhos e depois verdes, rastreabilidade, quebra de contrato) e só passa com elas aprovadas; gate sem verificação automática só com motivo, registrado em destaque. Sem gate aprovado e sem a sua aprovação, a etapa não muda, e um hook bloqueia escrever código do projeto antes da hora pelas ferramentas de edição e pelos comandos de shell que ele reconhece (veja [Limites das travas](#limites-das-travas)).
3. **Trabalha em dupla com você** (steering e mentorias). Em toda sessão, assume a persona de um engenheiro sênior que trata você pelo nome. Ajuda a depurar sem entregar a resposta pronta (`debug-socratico`), revisa o diff antes do PR (`pr-review`), verifica o impacto de mudanças em funções, rotas e contratos (`verificar-impacto`) e registra o que você aprendeu (`caderno-evolucao`).

**Arquitetura e engenharia antes de código.** A auditoria começa pela estrutura (camadas, fronteiras, contratos, dados, escala), passa pela engenharia (testes, entrega, operação) e só depois desce ao código. Problemas repetidos viram um achado na causa (ex.: "falta autorização central") e não dez achados de linha; o relatório separa "Arquitetura e engenharia" de "Código", e a nota geral dá peso dobrado a arquitetura, simplicidade, testes e observabilidade. A exceção é falha explorável no código (SQL injection, segredo exposto), que vai direto para o topo.

**O que o diferencia de pedir "revise meu código" ao assistente:**
- **Evidência, não opinião:** todo achado aponta arquivo, linha e o caminho até a falha; o que não pôde ser verificado aparece como "não validado".
- **Travas fora do modelo, com limites declarados:** hooks bloqueiam acesso a banco, escrita de código fora da etapa e aprovações sem resposta sua; a trilha em cadeia de hashes e o HMAC do estado mostram adulteração. Os hooks dificultam o contorno e registram a tentativa, mas não impedem evasão deliberada (veja [Limites das travas](#limites-das-travas)).
- **Ferramentas determinísticas:** scripts para arquivos alterados, regra de camadas, contrato OpenAPI, quebra de contrato contra a branch base, rastreabilidade requisito → teste e trilha de auditoria.
- **Você no controle:** a arquitetura nunca muda sem a sua decisão, quebra de contrato exige o seu aceite registrado e nada é commitado pelo sentinela.

**Para quem:** devs e times que usam Claude Code ou Kiro e querem auditar um projeto antes de produção, revisar cada PR (localmente ou na CI), implementar features com TDD e contrato primeiro, ou aprender com um mentor enquanto trabalham.

**Uso rápido:**
```bash
/sentinela:sentinela                         # escolhe as áreas e audita o projeto inteiro
/sentinela:sentinela --diff main             # audita só o que mudou na branch
/sentinela:sentinela --dev "filtro por status em GET /cameras"   # feature pelo pipeline com gates
```

## Modos

| Comando | O que faz |
|---|---|
| `/sentinela:sentinela` | Auditoria completa das áreas escolhidas (regressão, bugs, segurança, API, testes, performance, observabilidade, simplicidade, arquitetura, frontend, SEO, UX, infraestrutura), com nota, evolução histórica e até 2 propostas de arquitetura (área Arquiteto) |
| `/sentinela:sentinela --diff [base]` | Auditoria só das mudanças da branch e dos dependentes diretos (dia a dia e CI) |
| `/sentinela:sentinela --fix` | Auditoria e correção dos achados CRITICAL/HIGH confirmados, com teste antes |
| `/sentinela:sentinela --dev <feature> [--perfil=feature\|express\|bugfix\|refactor\|security-patch\|infra\|migracao]` | Pipeline: diagnóstico → grill-me (casos de canto e metas medíveis) → contrato OpenAPI + modelo de ameaças → domínio/portas + testes vermelhos → implementação → testes verdes, rastreabilidade e gates. Contrato e modelagem passam por revisão independente e ficam congelados depois dela. O avanço entre etapas é decidido por `estado.py`, não pelo modelo |

Só `/sentinela:sentinela` aparece no menu `/`: as demais skills têm `user-invocable: false` e são carregadas pelo agente ou pedidas em texto ("revise o diff antes do PR" carrega `pr-review`). Na instalação manual (`install.sh`), o comando é `/sentinela`. O agente também pode ser chamado em texto: "use o sentinela para auditar o projeto".

## Áreas (papéis)

Ao rodar `/sentinela`, aparece um seletor com seleção múltipla (no Kiro, uma lista numerada) e o sentinela usa só as etapas, skills e ferramentas das áreas marcadas:

| Área | Etapas da auditoria | Skills e ferramentas extras | Validação extra no `--dev` |
|---|---|---|---|
| Engenheiro de software | regressão, bugs, segurança, testes, simplicidade | `verificar-impacto`, `pr-review`, `debug-socratico`, `changed-files.sh`, `check-openapi-diff.py` | `security-auditor` |
| Arquiteto de software | simplicidade, arquitetura, API + **propostas de arquitetura** | `clean-arch`, `clean-arch-enforcer`, `design-api`, `grill-me`, `check-imports.sh`, `check-openapi(-diff).py` | `clean-arch-enforcer` |
| Desenvolvedor backend | bugs, segurança, API, performance, observabilidade | `backend-tdd`, `design-api`, `cv-pipeline-architect`, `verificar-impacto` | `security-auditor`, `api-route-tester` |
| Desenvolvedor frontend | frontend, SEO, bugs, performance | | `frontend-auditor` |
| UI/UX | UX e usabilidade, frontend (acessibilidade) | `ux-auditor` | `ux-auditor` |
| QA | regressão, testes, API, bugs | `backend-tdd`, `debug-socratico`, `check-trace.py` | `test-coverage-auditor` |
| DevOps | entrega e infraestrutura, observabilidade, segurança, performance | `devops-auditor` (hadolint, actionlint, trivy, checkov... se instalados) | `devops-auditor` |

- Pular o seletor: `/sentinela --papeis=backend,qa --diff main` ou `/sentinela --todos`.
- A última seleção fica em `.sentinela/papeis.json` e é usada quando não dá para perguntar (subagente, execução sem interação).
- A etapa 0 (contextualização) entra sempre; uma etapa da área escolhida que não se aplica ao projeto continua sendo pulada com motivo.
- Cada área traz um **catálogo de 50 verificações** (`skills/sentinela/references/verificacoes/<área>.md`, 350 no total), cada uma com id, tema, severidade padrão e como detectar. O relatório cita o id do item (`back-002`, `ux-015`, `ops-014`) e mostra, por área, quantas se aplicaram e quantas tiveram achado. Para ver um catálogo: `python3 skills/sentinela/scripts/papeis.py verificacoes devops --sev HIGH`.
- **Varredura automática**: 39 padrões dos catálogos (`references/verificacoes/padroes.json`) rodam por script antes da análise do modelo: `python3 skills/sentinela/scripts/varrer.py --papeis backend --diff main`. O agente confirma cada candidato lendo o código.
- **Catálogo do projeto**: regras do time em `.sentinela/verificacoes/<área>.md` (mesma tabela, ids próprios como `proj-001`) e padrões em `.sentinela/verificacoes/padroes.json` (mesmo formato do padrão: `ids`, `arquivos`, `regex`, `escopo`).
- Para mudar o que cada área inclui, edite `skills/sentinela/references/papeis.json` e os catálogos (os testes conferem se as skills e os scripts citados existem e se cada área tem pelo menos 50 verificações com ids únicos).

## Sem IA: pre-commit e CI

Os scripts rodam sozinhos, sem modelo e sem rede, para uma barreira barata em todo commit e PR:

- **pre-commit**: o repositório publica hooks em `.pre-commit-hooks.yaml` (`sentinela-segredos`, `sentinela-varrer`, `sentinela-workflows`, `sentinela-aceitos`). No projeto:
  ```yaml
  # .pre-commit-config.yaml
  repos:
    - repo: https://github.com/leozxinho/agent-sentinela
      rev: v2.13.1
      hooks:
        - id: sentinela-segredos
        - id: sentinela-varrer
  ```
- **CI**: `examples/ci-sem-ia.yml` roda a varredura nos arquivos alterados do PR, envia o SARIF para o code scanning do GitHub e checa segredos, workflows e aceites.
- Falso positivo ou risco aceito: registre em `.sentinela/ignore.yml` com `id`, `arquivo`, `motivo` e `expira` (formato em `skills/sentinela/references/aceites.md`).

## Ideias do AI-DLC usadas aqui

O sentinela adapta práticas do [AI-DLC](https://github.com/awslabs/aidlc-workflows) (AWS, licença MIT-0) e conversa com ele:

| Do AI-DLC | No sentinela |
|---|---|
| Revisor independente com ciclo apontar-corrigir e congelamento depois da revisão | skill `revisor-independente`, `estado.py revisar/descongelar`, hook de congelamento |
| Volta da validação para a implementação, com limite | `estado.py voltar` (máx. 3) |
| Escopos `security-patch` e `infra` | perfis do `--dev` |
| Registro de decisões (ADR) | skill `registrar-decisao` e `adr.py` |
| Modelagem de ameaças STRIDE | skill `modelagem-ameacas` (`ameacas.md` na etapa 3) |
| Requisitos não funcionais com SLI/SLO | skill `requisitos-nfr`, `RNF` no spec, conferidos pelo `check-trace.py` |
| Revisão Well-Architected | skill `revisao-well-architected` (área Arquiteto e DevOps) |
| Engenharia reversa persistente | skill `base-de-conhecimento` e `codekb.py` (com deriva arquitetural) |
| Checklist de casos de canto | `references/casos-de-canto.md`, usado pelo `grill-me` e pelo revisor |
| Rastreabilidade por elemento e origem das afirmações | `check-trace.py` (RNF, rota sem requisito, `[suposição]`) |
| Memória da organização, do time e do projeto | `memoria.py` |
| Linha de status | `estado.py statusline` |
| Artefatos aprovados no AI-DLC | `ponte-aidlc.py`: a auditoria confere se o código cumpre o que foi aprovado lá |

## Ideias do Caveman usadas aqui

Do [Caveman](https://github.com/JuliusBrussee/caveman) (Apache-2.0), reescritas em português: as disciplinas de execução do `--dev` (`migration`, `verify-and-stop`, `surgical-patch`, `safe-refactor`, `lean-build`, `caveman-commit`), o perfil `migracao` e o modo `--curto` do `pr-review` (`caveman-review`). Créditos e alterações em `NOTICE`.

## Plataformas

| Sistema | Situação | O que precisa |
|---|---|---|
| Linux | suportado (CI) | `bash`, `python3` 3.10+, `git`; `jq` e PyYAML opcionais (sem `jq` os hooks leem o payload com `python3`) |
| macOS | suportado | o `bash` do sistema (3.2) serve; `python3` 3.10+ (Homebrew ou python.org), `git`; `jq` e PyYAML opcionais (`brew install jq`, `pip3 install pyyaml`) |
| Windows | só com WSL | instale o WSL e rode o Claude Code ou o Kiro dentro dele, com as dependências do Linux. Git Bash, MSYS e Cygwin não são suportados: os hooks dependem de bash, caminhos POSIX e trava de arquivo da trilha |

`bash skills/sentinela/scripts/doctor.sh` confere a plataforma, as versões e as dependências.

## Instalação (plugin, recomendado)

```bash
claude plugin marketplace add /caminho/para/sentinela
claude plugin install sentinela@sentinela-local
```
Reinicie o Claude Code. Para atualizar depois de editar os arquivos: `claude plugin marketplace update sentinela-local && claude plugin update sentinela@sentinela-local`. Altere `version` em `.claude-plugin/plugin.json` e em `.claude-plugin/marketplace.json` a cada versão.

Se você tinha a instalação manual, remova-a para não duplicar skills: `./install.sh --uninstall` (faz backup em `~/.claude/backups/`).

O plugin inclui o **hook de bloqueio de banco**. Ele só age enquanto o sentinela está ativo: arquivo `.sentinela/ativo` com menos de 12 h no `.sentinela/` mais próximo da pasta do comando (subprojeto com o seu próprio `.sentinela/` decide por si), criado no início (`estado.py ativar`) e removido no fim de cada execução (`estado.py encerrar`, que na auditoria só desliga com o relatório válido), ou subagente `sentinela` em execução. Ele bloqueia clientes de banco (`psql`, `mysql`, `mongosh`, `redis-cli`, `sqlite3`...), migrações e seeds (`alembic`, `prisma migrate`, `manage.py migrate`...), containers de banco, `docker compose up` e conexões ou drivers carregados em código inline (`python -c`, `node -e`, heredoc e here-string para o interpretador). Reconhece o comando também dentro de `bash -c '…'`, `eval`, `xargs`, `timeout`, `nohup`, `if/then`, laços e `{ … }`, com caminho (`/usr/bin/psql`) ou guardado em variável (`P=psql; $P`).

**Limite:** o hook lê o texto do comando, então é uma trava contra o caminho comum e contra o erro honesto do modelo, não uma garantia contra evasão deliberada (um script em arquivo que abre a conexão, por exemplo, passa). A garantia de verdade é não deixar credenciais de banco ao alcance da sessão. Cada contorno encontrado vira caso em `tests/test_block_db.py`. Para liberar conscientemente numa sessão, abra o Claude com `SENTINELA_ALLOW_DB=1`.

O plugin também traz o **guardião** (`guardiao.py`), um cão de guarda que roda fora do modelo durante a auditoria (e confere o relatório no `estado.py encerrar`): bloqueia skill do sentinela fora das áreas escolhidas, bloqueia escrever o relatório à mão (ele só sai do `relatorio.py montar`) e não deixa o agente encerrar sem relatório completo e gerado pelo script, com `.sentinela/auditoria.json` válido. Fica fora do `--dev`, que já tem os gates do `estado.py`. Para desligar numa sessão: `SENTINELA_GUARDIAO=0`.

No `--dev`, o plugin também traz:
- **Bloqueio de escrita** (`guard-escrita.py`, PreToolUse em Write/Edit/Bash): nas etapas 1 a 3 só se escreve em `.sentinela/`. No Bash, detecta `>`, `>>`, `tee`, `touch`, `cp`/`mv`/`rsync`/`ln`, `sed -i`, `perl -i`, `dd of=`, `patch`, `rm`/`rmdir`/`unlink`, `mkdir`, `chmod`/`chown`, `curl -o/-O`, `wget`, `tar -x` (com `-C`), `unzip` (com `-d`) e o git que escreve (`checkout`, `reset`, `clean`, `switch`, `mv`, `rm`, `restore`, `worktree`, `rebase`, `stash`...), inclusive com `git -C`/`-c`/`--git-dir`. Entra em `bash -c`, `sh -c`, `eval`, `xargs`, `find -exec`/`-delete` e heredoc para shell; resolve symlinks e `$PWD`; comando que não dá para analisar é bloqueado enquanto a escrita está travada. Código inline (`python -c`, `node -e`, heredoc para o interpretador) é lido por heurística (`open(..., 'w')`, `writeFile`, `Path(...).write_text`, `os.remove`, `shutil.rmtree`); script em arquivo não é detectado: o hook lê o texto do comando e não impede evasão deliberada.
- **Arquivos de controle protegidos**: `estado.json`, `atual`, `turno-usuario`, `ativo` e `audit.jsonl` não aceitam escrita, remoção nem movimentação pelo agente (Write/Edit/Bash); só os scripts mexem neles. `estado.json` e `turno-usuario` levam HMAC com chave fora do projeto (`~/.sentinela/chave`, criada no primeiro uso, 0600): alteração por fora é recusada e registrada como `estado_adulterado`. Limite: quem tem acesso ao seu usuário no sistema lê a chave; a proteção é contra o agente, não contra você.
- **Aprovação verificada** (`estado.py hook-turno`, em UserPromptSubmit e após AskUserQuestion): `estado.py aprovar` só aceita se o usuário respondeu depois do pedido. Sem os hooks (instalação manual, atalho do Kiro), `aprovar --nao-verificada` registra a aprovação como não verificada; o script só aceita essa opção quando `install.sh` ou `install-kiro.sh` gravou o marcador `~/.sentinela/sem-hooks` e o projeto não tem `.sentinela/turno-usuario` (sinal de que o hook funciona). Aprovação não verificada aparece em destaque na linha de status e no `estado.py relatorio`.

Nas sessões abertas em projeto que já usa o sentinela (com `.sentinela/` na pasta ou acima), o hook `SessionStart` carrega o **steering do sentinela** (persona de mentor + verificação de impacto; ver seção Steering). Desligar: `SENTINELA_STEERING=0`.

## Limites das travas

As travas rodam fora do modelo, mas não são uma sandbox. O que elas **não** garantem:

- **Os hooks leem o texto do comando.** `block-db.sh` e `guard-escrita.py` reconhecem os programas, opções e formas de aninhamento listados acima (`bash -c`, `eval`, `xargs`, `find -exec`, heredoc...). Um script em arquivo (`python3 gera.py`), código montado em tempo de execução ou um programa que eles não conhecem passa. Código inline (`python3 -c`, `node -e`) é lido por heurística.
- **A chave do HMAC fica no seu usuário** (`~/.sentinela/chave`). O hook bloqueia comandos que a recebem como argumento, mas quem roda como você consegue lê-la por outros caminhos e assinar um estado falso. A cadeia de hashes do `audit.jsonl` mostra linha alterada ou removida, não um arquivo inteiro reescrito com a chave.
- **Saídas declaradas existem e ficam registradas:** `gate ok --manual "<motivo>"`, `aprovar --nao-verificada` (só em instalação sem hooks) e `encerrar --sem-relatorio "<motivo>"` aparecem em destaque na trilha, na linha de status e no relatório final. Confira-os.
- **Sem os hooks** (instalação manual, atalho do Kiro), valem só os scripts e as instruções: o bloqueio de escrita e de banco não roda.
- **Os gates provam o que medem:** testes vermelhos e depois verdes, contrato válido, rastreabilidade e quebra de contrato. Teste fraco que passa continua passando; a revisão independente e você são a outra metade.

## Perfis do `--dev`

| Perfil | Etapas | Para |
|---|---|---|
| `feature` (padrão) | 1 2 3 4 5 6 | feature nova; 3 (contrato) é condicional |
| `express` | 1 4 5 6 | mudança trivial sem contrato público (antigo `--skip-grill`) |
| `bugfix` | 1 4 5 6 | defeito conhecido: teste que reproduz, correção, validação |
| `refactor` | 1 4 5 6 | estrutura sem mudar comportamento: testes de caracterização verdes antes |
| `security-patch` | 1 4 5 6 | vulnerabilidade ou CVE: ameaça do fluxo afetado, teste que reproduz a exploração, revisão independente |
| `migracao` | 1 2 4 5 6 | schema, dados, contrato ou dependência: plano de ida e volta (expandir → migrar → verificar → contrair) revisado; contração destrutiva só com pedido explícito; nunca roda migração contra banco |
| `infra` | 1 2 4 5 6 | IaC, CI/CD, deploy: desenho de infraestrutura (metas, Well-Architected, rollback) revisado, validação estática |

**Revisão independente e congelamento**: nas etapas de desenho (feature: 3 e 4; infra e migracao: 2 e 4; security-patch: 4), um subagente que não escreveu o artefato revisa sem ver o raciocínio de quem escreveu (skill `revisor-independente`, até 3 rodadas). Depois do veredito PRONTO, `estado.py` guarda o hash dos artefatos e um hook bloqueia editá-los: sugestões tardias vão para o pedido de aprovação; mudança só quando você pedir (`estado.py descongelar`). Pendências após 3 rodadas exigem a sua aprovação.

**Disciplinas** (`references/disciplinas.md`): cada perfil diz até onde ir e quando parar: correção cirúrgica (bugfix), refatoração segura (refactor), construção enxuta (feature), migração (migracao) e verificar e parar (etapa 6). O relatório final sugere a mensagem de commit, sem commitar.

**Volta controlada**: quando a causa de uma falha está numa etapa anterior, `estado.py voltar <slug> 4|5 "<causa>"` reabre a etapa certa em vez de "consertar" testes; no máximo 3 voltas por feature.

**Linha de status** (Claude Code): para ver a feature e a etapa no rodapé, em `~/.claude/settings.json`:
```json
{ "statusLine": { "type": "command", "command": "python3 <pasta do plugin>/skills/sentinela/scripts/estado.py statusline" } }
```
Fora de uma feature em andamento, não imprime nada. Se você já tem uma linha de status, chame os dois comandos no mesmo script.

## Instalação manual

```bash
./install.sh
```
Copia o agente e as skills para `~/.claude` e importa o steering no `~/.claude/CLAUDE.md` (`--sem-steering` para não importar). Não inclui os hooks.

## Kiro

```bash
./install-kiro.sh                        # global (~/.kiro)
./install-kiro.sh --workspace <projeto>  # só no projeto
./install-kiro.sh --uninstall            # remove (com backup)
```
Instala as skills em `~/.kiro/skills/` e o agente em `~/.kiro/agents/sentinela.json`, com o hook de bloqueio de banco embutido (`preToolUse` em `execute_bash`).
- Agente isolado e com bloqueio: `kiro-cli chat --agent sentinela`, depois peça "auditoria completa", "--diff main" ou "--dev <feature>".
- Atalho: `/sentinela [--diff|--fix|--dev ...]` em qualquer chat. Nesse caso o hook não está ativo (a regra continua valendo).
- O agente é gerado no formato JSON do Kiro CLI 2.x. No Kiro CLI V3 ou no Kiro IDE 1.0, rode `/upgrade-agent` uma vez.
- Depois de editar o repositório, rode `./install-kiro.sh` de novo (o Kiro usa cópias, não lê o repositório).

## Steering do sentinela (persona de mentor + verificação de impacto)
Instruções que valem em toda conversa, não só quando o sentinela é chamado. Fonte única: `skills/sentinela/references/steering.md`.

Mentorias sob demanda, roteadas pelo steering:

| Situação | Skill |
|---|---|
| Mudança em função compartilhada, handler, rota, payload, status HTTP ou contrato | `verificar-impacto`: `changed-files.sh` → `rg` pelos dependentes → `check-openapi-diff.py --rota`, com os riscos explicados em tom de dupla |
| Erro, stack trace ou teste falhando | `debug-socratico`: guia a investigação (hipótese, o que observar) antes do patch; depois, menor correção segura + teste que reproduz o bug |
| Revisão do diff ou pré-PR | `pr-review`: bloqueante / risco em produção / sugestão, com `arquivo:linha`; roda `check-openapi-diff.py` e `check-imports.sh` quando se aplicam |
| Retrospectiva ou resumo do dia | `caderno-evolucao`: acrescenta ao `~/.mentor-agent/learning-log.md` o que destravou, a armadilha evitada e um mini-desafio no repositório |

| Onde | Como é carregado | Desligar |
|---|---|---|
| Claude Code (plugin) | hook `SessionStart` (`steering.sh --sessao`) injeta o steering no início de cada sessão **em projeto com `.sentinela/`** (na pasta ou acima; a pasta nasce na primeira execução do `/sentinela`), já com o perfil lido | `SENTINELA_STEERING=0` no ambiente (`=sempre` injeta em qualquer pasta) |
| Claude Code (manual) | `install.sh` grava `~/.claude/sentinela-steering.md` e adiciona `@~/.claude/sentinela-steering.md` ao `~/.claude/CLAUDE.md` (com backup; removido no `--uninstall`) | `./install.sh --sem-steering` |
| Kiro | `install-kiro.sh` grava `<kiro>/steering/sentinela.md` (`inclusion: always`) e o inclui nos recursos do agente | `./install-kiro.sh --sem-steering` |

- **Onboarding uma vez só:** na primeira sessão o agente pergunta seu nome e o nome que você quer dar a ele, e grava em `~/.mentor-agent/profile.json` (`perfil.py salvar`). Depois disso assume a persona de engenheiro sênior em dupla com você. Trocar os nomes: `python3 <scripts>/perfil.py apagar`.
- O steering é curto (cerca de 460 palavras) porque entra em toda sessão: fica a persona, o roteamento e as regras fixas; o passo a passo mora nas skills.
- **Outro estilo de resposta ativo** (ex.: plugin de respostas curtas): ele manda na forma e no tamanho; da persona ficam o nome, o respeito e o porquê em achados bloqueantes.
- Relatórios e artefatos do sentinela continuam no formato do agente; a persona fica na conversa em volta.
- Use só um jeito por ferramenta: plugin **ou** instalação manual no Claude Code (o `doctor.sh` avisa se o steering estiver carregado duas vezes).

## Estado no projeto auditado: `.sentinela/`

| Caminho | Para quê | Versionar? |
|---|---|---|
| `ativo` | Liga o bloqueio de banco durante a execução (`estado.py ativar` / `encerrar`) | não (`.gitignore`) |
| `atual`, `turno-usuario` | Feature do `--dev` em andamento e hora da última resposta do usuário | não (`.gitignore`) |
| `audit.jsonl` | Trilha só de acréscimo, em cadeia de hashes (cada linha guarda o sha256 da anterior; `estado.py verificar-trilha` aponta a primeira linha alterada): gates, aprovações, avanços, bloqueios de banco e de escrita, auditorias | opcional |
| `papeis.json` | Última seleção de áreas do `/sentinela` (usada em CI e subagente) | sim, se o time usa as mesmas áreas |
| `verificacoes/` | Catálogo e padrões próprios do projeto, somados aos do sentinela | sim |
| `aprendizados.md` | Memória do projeto: regras aprendidas com correções do usuário, lidas no início de cada execução | sim |
| `time.md` | Memória do time (vale sobre a da organização em `~/.sentinela/org.md`; abaixo da do projeto) | sim |
| `arquitetura.yml` | Regras de dependência entre módulos (o que pode e o que não pode depender de quê, com o motivo ou o ADR), conferidas por `codekb.py regras` na CI e no pre-commit | sim |
| `codekb/` | Base de conhecimento do repositório: `inventario.md` e `meta.json` (script) e `arquitetura.md` (modelo); mostra a deriva arquitetural entre execuções | opcional (útil em PR) |
| `ignore.yml` | Achados aceitos, com motivo e data de expiração; com `id` do catálogo, vale também para `varrer.py` e a CI (CRITICAL nunca é aceito) | sim (revise no PR) |
| `auditorias/*.md` | Histórico de relatórios com notas no cabeçalho | opcional |
| `<feature>/` | Artefatos do `--dev` (`estado.json`, `estado.md`, `spec.md`, `openapi.yaml`, `ameacas.md`, `testes.md`) | opcional |
| `imports-proibidos.txt` / `imports-permitidos.txt` | Ajustes do gate de imports | sim |

Exemplo de `ignore.yml`: `skills/sentinela/references/aceites.md`. Formato do histórico: `skills/sentinela/references/historico.md`.

## Scripts (`skills/sentinela/scripts/`)

| Script | Uso |
|---|---|
| `check-imports.sh [dir...]` | Gate da regra de dependência (Python, TS/JS, Go, Java/Kotlin). 0 aprovado, 1 reprovado, 3 sem camadas |
| `check-openapi.py <arquivo>` | Gate do contrato: segurança, `problem+json`, paginação, 2xx. 0 aprovado, 1 reprovado, 2 inválido |
| `estado.py <comando> <slug>` | Máquina de estados do `--dev` (init, que recusa com outra feature em andamento salvo `--substituir`, config, gate (roda as verificações da etapa; `ok --manual "<motivo>"` fica em destaque), revisar, descongelar, pedir-aprovacao, aprovar, pular, voltar, avancar, status), `relatorio` (resumo da trilha), `verificar-trilha` (cadeia de hashes do `audit.jsonl`), `ativar`/`encerrar` e `statusline`. 0 ok, 1 recusado, 2 uso inválido |
| `_comum.py` | Módulo comum dos scripts: chave do HMAC (`~/.sentinela/chave`, 0600), assinatura de `estado.json` e `turno-usuario`, trilha em cadeia de hashes e lista dos arquivos de controle |
| `memoria.py ler\|adicionar\|onde` | Memória em três níveis: organização (`~/.sentinela/org.md`), time (`.sentinela/time.md`) e projeto (`.sentinela/aprendizados.md`) |
| `codekb.py gerar\|status\|grafo\|regras\|metricas\|propor-regras` | Base de conhecimento do repositório e **deriva arquitetural**: dependências novas entre módulos desde a última base. `status`: 0 atual, 1 desatualizada, 2 ausente. `regras`: reprova ciclo entre módulos (sempre) e dependência proibida em `.sentinela/arquitetura.yml` (gate de CI e pre-commit). `metricas`: acoplamento por módulo (quem depende dele, de quem ele depende, instabilidade), órfãos e módulos sem teste, comparados com a base anterior. `propor-regras [--gravar]`: rascunho do `arquitetura.yml` a partir do código atual, com as dependências suspeitas comentadas |
| `relatorio.py montar <auditoria.json>` | Gera o relatório da auditoria a partir de dados: o agente grava um JSON (`relatorio.py schema` dá o exemplo) e o script valida, calcula nota geral, contagens, "fora das áreas", evolução e o `.achados.json` (SARIF), e registra na trilha. JSON inválido não grava nada |
| `guardiao.py verificar <relatorio.md>` | Cão de guarda: confere se o relatório cumpre o combinado (gerado pelo `relatorio.py`, seções, nota, etapas das áreas, 'fora das áreas', evidência por achado). Nos hooks do plugin, bloqueia skill fora das áreas escolhidas, bloqueia escrever o relatório à mão e não deixa o agente encerrar sem relatório completo (uma vez; depois libera e registra na trilha). Não julga se o achado está certo: isso é do `revisor-independente`. `SENTINELA_GUARDIAO=0` desliga |
| `check-deps.py [pasta]` | Dependências: importada e não declarada em manifesto reprova; declarada e não usada (nem import, nem script, nem CI) vira aviso. Python e JS/TS, sem rede |
| `check-ameacas.py .sentinela/<feature>` | Gate do modelo de ameaças: diagrama com fronteira de confiança, STRIDE válido, toda ameaça de risco alto com mitigação ligada a um R/CA do spec ou aceite registrado |
| `check-migracao.py .sentinela/<feature>` | Gate do plano de migração: seções obrigatórias, expandir → migrar → verificar → contrair, caminho de volta, contração separada e com pedido explícito |
| `adr.py pasta\|lista\|novo\|status\|verificar` | ADRs: detecta a pasta e o estilo de nome, numera sem reutilizar, aplica o modelo, mantém o `index.md` e marca substituídos. `verificar`: todo ADR aceito precisa de uma regra em `arquitetura.yml` que o cite ou de um teste/script existente em "Como verificar" |
| `ponte-aidlc.py detectar\|requisitos\|cobertura` | Lê o AI-DLC do projeto (`aidlc/`): requisitos aprovados (FR, NFR, US, AC), GAP/ORPHAN do `traceability.json` e ids sem teste. Só leitura |
| `check-openapi-diff.py <contrato> [base]` | Quebra de contrato contra a base (merge-base, num `git worktree` temporário para manter `$ref` relativos) ou `--base-arquivo`. Motor: `oasdiff` se instalado, senão comparação interna. Com `api-consumers.yaml`, diz quais consumidores quebram. `--rota "GET /path"` (repetível) filtra por rota; `--json` para saída estruturada. 0 sem quebra, 1 quebra, 2 erro |
| `steering.sh [--sessao \| --sem-perfil]` | Imprime o steering para o Claude Code (`--sessao`: hook `SessionStart` do plugin, só em projeto com `.sentinela/`; `--sem-perfil`: saída estática do `install.sh`) |
| `papeis.py menu\|lista\|resolver [--curto]\|salvar\|salvo\|verificacoes` | Áreas escolhidas (`references/papeis.json`) → etapas, skills, scripts, validações do `--dev` e catálogo de verificações. `menu` gera as perguntas do seletor |
| `custo.py [--ultimas N]` | Consumo de tokens das últimas execuções do agente sentinela no projeto (transcritos locais do Claude Code): turnos, base fixa, total relido, saída e o que mais pesou. Para medir se uma mudança reduziu o gasto |
| `varrer.py [--papeis X\|--todos] [--diff [base]] [--json\|--resumo [ARQ]\|--sarif ARQ] [--falhar-em SEV]` | Padrões automáticos dos catálogos: candidatos com `arquivo:linha`, respeitando aceites. Reprova em HIGH por padrão |
| `aceitos.py validar\|listar` | Confere `.sentinela/ignore.yml`: motivo e expiração obrigatórios, entradas vencidas (requer PyYAML) |
| `sarif.py <achados.json> [-o ARQ]` | Converte achados em SARIF 2.1.0 (code scanning do GitHub) |
| `check-design-tokens.py [pastas] [--max N]` | Cores e medidas soltas fora dos tokens do design system (Frontend, UI/UX) |
| `check-i18n.py <locales> [--base] [--codigo]` | Chaves de tradução faltando entre idiomas ou usadas no código sem tradução |
| `check-workflows.py [pasta]` | Segurança do GitHub Actions: `pull_request_target` com código do PR, injeção em `run:`, permissões, actions sem SHA (requer PyYAML) |
| `check-secrets.py [caminhos]` | Segredos versionados nos arquivos rastreados, com valores mascarados (complementa o gitleaks, que cobre o histórico) |
| `perfil.py ler\|salvar\|apagar` | Perfil de mentoria do steering (`~/.mentor-agent/profile.json`: `user_name`, `agent_name`, `dynamic`). Nomes validados (1 a 40 caracteres) |
| `check-trace.py .sentinela/<feature> [--spec]` | Gate de rastreabilidade: requisito (`R1`) e não funcional com meta (`RNF1`) → critério (`CA1 (R1)`) → teste no `testes.md`; rota do `openapi.yaml` sem requisito reprova; afirmação do diagnóstico sem origem e suposições viram aviso. `--spec` confere só o spec (etapas 2 e 3). 0 aprovado, 1 reprovado, 2 spec sem IDs |
| `changed-files.sh [base]` | Arquivos alterados para `--diff` |
| `doctor.sh` | Diagnóstico: plataforma (bash, Windows sem WSL reprova), dependências (`python3` 3.10+, `jq`, PyYAML, `git`), instalações desatualizadas ou duplicadas (plugin, manual, Kiro) e estado do projeto (`.gitignore`, marcador vencido, trilha, `ignore.yml` vencido). 0 ok, 1 falha |
| `block-db.sh` | Hook PreToolUse que bloqueia acesso a banco |
| `guard-escrita.py` | Hook PreToolUse (Write/Edit/Bash) que bloqueia escrita de código nas etapas 1 a 3 do `--dev`, escrita em artefato congelado e qualquer mudança nos arquivos de controle de `.sentinela/` |

## Mapa de consumidores da API (opcional)

`api-consumers.yaml`, ao lado do contrato ou na raiz do projeto auditado, versionado:
```yaml
- rota: GET /v1/cameras/{id}       # método + path; o nome do parâmetro de path não importa
  consumidores: [app-mobile, servico-relatorios]
- rota: /v1/eventos                # sem método = todos os métodos
  consumidores: [dashboard]
```
Com ele, `check-openapi-diff.py` diz quem quebra, e não só qual campo sumiu. Para o motor mais completo, instale o `oasdiff` (`go install github.com/oasdiff/oasdiff@latest` ou `brew install oasdiff`); sem ele, a comparação interna cobre os casos principais.

## Diagnóstico

Se um hook parece não agir ou depois de atualizar o repositório:
```bash
bash skills/sentinela/scripts/doctor.sh        # do repositório: compara as cópias instaladas
bash <scripts do sentinela>/doctor.sh          # na raiz de um projeto auditado: estado de .sentinela/
```

## Desenvolvimento

```bash
python3 -m pytest -q           # testes dos scripts e hooks (pytest.ini: só tests/; sem custo de API)
ruff check .                    # lint (config em ruff.toml; o fixture de eval fica de fora)
python3 evals/validar.py        # scripts x gabarito do projeto de exemplo (sem custo)
./release.sh 2.9.0              # prepara uma versão: plugin.json, marketplace.json, CHANGELOG e tags dos exemplos
```
Para lançar: escreva as mudanças no topo do `CHANGELOG.md` sob `## Não lançado`, rode `./release.sh X.Y.Z` e siga os comandos que ele imprime (ele não commita nem cria a tag).

A CI (`.github/workflows/ci.yml`) roda lint, `shellcheck`, sintaxe dos scripts e os testes em cada push e pull request.

## Projeto de exemplo

`evals/fixture-api/` é um projeto com 13 defeitos plantados (`evals/GABARITO.md`), usado pelos testes (`pytest`) e útil para experimentar o sentinela à mão. Tudo aqui roda sem custo: nada no repositório chama API paga.

`python3 evals/validar.py` roda os scripts sobre uma cópia do projeto e confere contra o gabarito: hoje 9 itens são achados por script (incluindo o bloqueio de banco) e 5 só a auditoria com o agente encontra. Rode depois de mexer em scripts ou padrões.

## CI

`examples/ci-sem-ia.yml` roda a varredura automática (`varrer.py`) e os gates em cada pull request, sem IA e sem custo.

## Estrutura

```
.claude-plugin/        plugin.json e marketplace.json
agents/sentinela.md    o agente (modos, ordem das etapas, relatório)
hooks/hooks.json       hooks: bloqueio de banco, bloqueio de escrita no --dev, registro de resposta do usuário
skills/                33 skills; skills/sentinela/ tem o atalho, scripts/ e references/
evals/                 projeto de exemplo com defeitos plantados (usado pelos testes)
tests/                 testes dos scripts e hooks (pytest)
examples/              workflow de CI
install.sh             instalação manual / --uninstall
```

## Licença

Apache-2.0 (arquivo `LICENSE`).
