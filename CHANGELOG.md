# Changelog

## Não lançado

- **Bloqueio de banco em código de várias linhas (`block-db.sh`)**: passavam pelo hook o driver seguido da aspa que fecha o código (`python3 -c 'import psycopg2'`), o driver no meio da lista (`import os, redis`), o `-c`/`-e` com o código em várias linhas, o heredoc (`python3 - <<'EOF'`, `cat <<EOF | python3`) e a here-string. Só conta o corpo que o interpretador executa: escrever um arquivo que usa o driver (`cat > repo.py <<EOF`) continua liberado. Os contornos e os vizinhos legítimos viraram casos em `tests/test_block_db.py`.

## 2.13.0

- **Arquivos de controle protegidos (P0.1)**: `guard-escrita.py` bloqueia escrever, apagar ou mover `estado.json`, `atual`, `turno-usuario`, `ativo` e `audit.jsonl` (Write/Edit/MultiEdit/NotebookEdit e Bash: `>`, `rm`, `unlink`, `mv`, `cp`, `sed -i`, `touch`, `truncate`), e comando que recebe a chave (`~/.sentinela/chave`) como argumento. `estado.json` e `turno-usuario` passam a ter HMAC (chave em `~/.sentinela/chave`, 0600, criada no primeiro uso; `estado.json` antigo sem assinatura é aceito e assinado na próxima gravação); assinatura que não confere: recusa e evento `estado_adulterado`. `audit.jsonl` vira cadeia de hashes (campo `ant`) gravada com trava de arquivo por todos os scripts, inclusive `block-db.sh`; `estado.py verificar-trilha` aponta a primeira linha alterada. Novos `estado.py ativar` e `encerrar` substituem `date +%s > .sentinela/ativo` e `rm -f .sentinela/ativo` nas instruções do agente e do pipeline. Novo módulo `scripts/_comum.py`.
- **`aprovar --nao-verificada` restrito (P0.2)**: só é aceito quando `install.sh` ou `install-kiro.sh` gravou `~/.sentinela/sem-hooks` (instalação sem os hooks; o `--uninstall` remove) e o projeto não tem `.sentinela/turno-usuario`; recusa vira `nao_verificada_recusada` na trilha. O agente não pode criar o marcador (bloqueado pelo `guard-escrita.py`). Aprovação não verificada aparece em destaque na linha de status, no `estado.py relatorio` e no relatório final do `--dev`.
- **Gate verificado pelo script (P0.3)**: `estado.py gate <slug> ok` roda as verificações da etapa em vez de aceitar a palavra do modelo: etapa 3 `check-openapi.py` e `check-ameacas.py` (quando há `ameacas.md`); etapa 4 testes novos falhando com código 1 (verdes no perfil refactor; outro código é erro de coleta); etapas 5 e 6 testes verdes, `check-trace.py` e `check-openapi-diff.py` no contrato configurado (quebra só passa com `Quebra de contrato aceita` no `spec.md`). Comando, código de saída e hash da saída vão para `estado.json` e para a trilha. Novo `estado.py config <slug> teste|contrato` (travado a partir da etapa 4) e `gate <slug> ok --manual "<motivo>"`, registrado como `gate_manual` e destacado no `estado.py relatorio`.
- **Encerrar só com relatório (P0.4)**: `estado.py encerrar` confere o relatório da auditoria desta execução (mesmas regras do hook de fim do guardião) e só então remove `.sentinela/ativo`; execução do `--dev` encerra sem relatório de auditoria. Execução que falhou: `encerrar --sem-relatorio "<motivo>"`, registrado como `encerrado_sem_relatorio`. A mensagem do hook de fim, a skill `sentinela`, `references/relatorio.md` e o `doctor.sh` deixam de mandar `rm -f .sentinela/ativo` (que o hook de controle bloqueia).
- **Bloqueio de escrita mais difícil de contornar (P0.5)**: `guard-escrita.py` analisa `bash`/`sh`/`zsh -c`, `eval`, `xargs`, `find -exec`/`-execdir`/`-delete` e heredoc para shell de forma recursiva; entende as opções globais do git (`-C`, `-c`, `--git-dir`) e os subcomandos `reset`, `clean`, `switch`, `mv`, `rm`, `restore`, `worktree` e `rebase`; cobre `rm`, `rmdir`, `unlink`, `mkdir`, `chmod`, `chown`, `curl -o/-O/--output`, `wget -O/-P`, `tar -x` (com `-C`), `unzip -d`, `rsync` e `ln` com origem no projeto; resolve symlinks (`realpath`) no bloqueio e nos artefatos congelados e expande `$PWD`/`$(pwd)`/`$HOME`; bloqueia comando que não dá para analisar enquanto a escrita está travada; heurística para código inline (`open(..., 'w'/'a')`, `writeFile`, `Path(...).write_text`, `os.remove`, `shutil.rmtree`). Os 9 contornos da revisão e 45 vizinhos viraram casos em `tests/test_guard_escrita.py`, com 24 comandos legítimos que continuam passando (`bash -c 'pytest -q'`, `git -C . status`, `rm -rf /tmp/x`, `mkdir /tmp/y`...).
- **Slug validado (P0.6)**: todo comando do `estado.py` que recebe `<slug>` (e o `status` e o `relatorio`) recusa com saída 2 o que não casa com `^[a-z0-9][a-z0-9-]{0,63}$` (impede `../` e caminhos fora de `.sentinela/`). O slug lido de `.sentinela/atual` também é validado: `guard-escrita.py` bloqueia (saída 2), o guardião e a linha de status ignoram.
- **`estado.py` acha a raiz do projeto (P1.1)**: roda de qualquer subpasta; usa a pasta com `.sentinela/` mais próxima acima, senão a raiz do git, senão a pasta atual. Caminhos de arquivo nos argumentos (`revisar`, `config contrato`, `verificar-trilha`) continuam relativos à pasta onde o comando foi rodado e são gravados relativos à raiz.
- **Uma regra só para raiz, ativo e trilha (P1.2)**: `scripts/_comum.py` concentra achar a raiz (`.sentinela/` mais próximo; para comandos, raiz do git ou pasta atual na falta dele), saber se o sentinela está ativo (`.sentinela/ativo` com menos de 12 h), gravar na trilha em cadeia e validar o slug. `estado.py`, `guard-escrita.py`, `guardiao.py` e `relatorio.py` deixam de ter cópias próprias; `relatorio.py montar` rodado de subpasta grava na raiz. `block-db.sh` segue a mesma regra: o `.sentinela/` mais próximo decide, e um subprojeto com o seu próprio `.sentinela/` inativo não herda mais o ativo do projeto de fora. Um teste garante que nenhum script reimplementa essas funções.
- **`init` não atropela feature em andamento (P1.3)**: com outra feature em andamento, `estado.py init` recusa e diz qual; `--substituir` a marca como PAUSADA (evento `pausada` na trilha) antes de iniciar a nova. Retomar a pausada: `init <slug> --from N --substituir`.
- **Sem traceback em número inválido (P1.4)**: `estado.py pular <slug> abc`, `init --from abc` e `voltar <slug> abc` saem com código 2 e mensagem de uso; `SENTINELA_GATE_TIMEOUT` inválido usa o padrão. Os demais scripts que leem número dos argumentos (`custo.py --ultimas`, `check-design-tokens.py --max`, `adr.py status`/`--substitui`, `papeis.py`) já validavam e ganharam testes de regressão.
- **`pytest.ini` com `testpaths = tests` (P1.5)**: `pytest` sem argumentos na raiz deixa de coletar o teste do projeto de exemplo das evals (`evals/fixture-api/tests`).
- **README honesto sobre as travas (P1.6)**: "o código do projeto não pode ser escrito antes da hora" e "travas que o modelo não consegue ignorar" davam garantia que os hooks não dão. Nova seção "Limites das travas": os hooks leem o texto do comando (script em arquivo e código montado em tempo de execução passam), a chave do HMAC fica no usuário, as saídas declaradas (`--manual`, `--nao-verificada`, `--sem-relatorio`) ficam em destaque, sem hooks não há bloqueio e os gates provam só o que medem.
- **Licença Apache-2.0 (P2.1)**: arquivo `LICENSE` com o texto oficial; `plugin.json` ganha `license`, `homepage` e `repository`; README com a seção Licença.
- **Steering só em projeto que usa o sentinela (P2.2)**: o hook `SessionStart` (`steering.sh --sessao`) injeta a persona e o roteamento só quando há `.sentinela/` na pasta da sessão ou acima; antes injetava em todo repositório git. `SENTINELA_STEERING=sempre` mantém o comportamento de injetar em qualquer pasta. Instalação manual e Kiro continuam com o steering estático (importado no `CLAUDE.md` / `inclusion: always`).
- **Descrições das skills curtas (P2.3)**: as 33 descrições, que entram no contexto de toda sessão, caem de 12.495 para 6.545 caracteres (máximo 215 por skill), mantendo o gatilho de uso de cada uma. Um teste limita a 220 por skill e 6.800 no total.
- **Contexto fixo menor, modos em referências (P2.4)**: o que entra em toda execução cai de 24,1 mil para 19,0 mil caracteres (agente 14.124 → 12.120; `regras-comuns.md` 6.846 → 3.918; skill `sentinela` 3.158 → 2.967). Instruções de um modo só vão para referências lidas sob demanda: `references/fix.md` (`--fix`), `aceites.md` (só com `ignore.yml`), `historico.md` (formato salvo), `memoria.md` (antes de gravar memória), `aidlc.md` (só com intents do AI-DLC) e o catálogo e a varredura do `--diff` em `auditoria-diff.md`. Saem do agente as regras repetidas das regras comuns e a descrição longa (682 → 262 caracteres).
- **Arquivos sempre fechados e exceções largas justificadas (P2.5)**: `ruff.toml` passa a exigir `SIM115` (`open` sem `with`) e `BLE001` (`except Exception`). As 16 aberturas sem `with` (`check-ameacas`, `check-design-tokens`, `check-i18n`, `check-migracao`, `check-trace`, `custo`, `estado`) usam `with`; `estado.py commit()` captura só `OSError`/`SubprocessError`; os `except Exception` que restam são de hooks e da linha de status, que nunca podem travar o trabalho, e do leitor de YAML, cada um com `noqa` e o motivo.
- **Plataformas (P2.6)**: `doctor.sh` ganha a seção Plataforma (versão do bash; Linux, macOS e WSL ok; Git Bash, MSYS e Cygwin reprovam com a indicação do WSL) e reprova `python3` anterior a 3.10, a versão mínima real dos scripts (`zip(strict=)`). README com a tabela por plataforma.
- **Actions fixadas por SHA (P2.7)**: `ci.yml` e `examples/ci-sem-ia.yml` usam o SHA de 40 caracteres com a versão no comentário (`checkout` v4.4.0, `setup-python` v5.6.0, `setup-go` v5.6.0, `upload-sarif` v3.39.7). `check-workflows.py` passa a avisar (LOW) action oficial (`actions/`, `github/`) fixada por tag. A CI confere com `verificar-trilha` a trilha de exemplo `examples/audit-exemplo.jsonl`. Correção: `verificar-trilha` com arquivo inexistente dizia "íntegra"; agora sai com erro 2.
- **Hook de banco mais leve fora de projeto (P2.8)**: `block-db.sh` sai antes de chamar `jq` ou `python3` quando não há `SENTINELA_FORCE`, o subagente não é o sentinela e não existe `.sentinela/` acima do `cwd` (lido do payload pelo próprio bash). `cwd` com escape JSON segue o caminho completo.
- **Bloqueio de banco mais difícil de contornar (`block-db.sh`)**: a posição de comando agora inclui `{`, palavras do shell (`if`, `then`, `do`, `else`, `while`, `!`), `eval`, `bash -c '…'` / `sh -lc "…"`, `xargs`, `timeout`, `nohup`, `nice -n`, `stdbuf`, `watch` e caminho antes do programa (`/usr/bin/psql`, `./node_modules/.bin/prisma`). Novos padrões: cliente guardado em variável (`P=psql; $P`) e código inline que só carrega o driver (`node -e "require('pg')"`, `python -c 'import redis'`). Corrige 13 contornos que passavam; todos viraram casos em `tests/test_block_db.py`, junto com 13 vizinhos que não podem dar falso positivo. README deixa claro o limite do hook (lê o texto do comando, não impede evasão deliberada).
- **Menos tokens por auditoria** (medido em 2 execuções reais: 44 a 46 turnos, ~4 milhões de tokens relidos de cache; base fixa de ~45 mil tokens relida a cada turno = metade do total, resultados de ferramenta = um quarto):
  - agente com `tools:` fechado (Bash, Read, Grep, Glob, Write, Edit, Skill): não herda as ferramentas de MCP da sessão;
  - `regras-comuns.md`, lido em toda execução, cai de 12 para 7 mil caracteres: o catálogo de scripts vai para `references/scripts.md`, consultado por linha;
  - `papeis.py resolver --curto` (1,9 mil caracteres em vez de 5,3 mil) e `varrer.py --resumo` (um bloco por id; detalhe em `.sentinela/varredura.json`);
  - agente: meta de até 25 turnos, leitura por trecho (`rg -n -C 3`, `sed -n`), nada de `cat` de arquivo inteiro com mais de 150 linhas, sem reler relatórios anteriores.
- **`custo.py`**: mede o consumo das execuções do sentinela a partir dos transcritos locais do Claude Code, para comparar antes e depois.

## 2.12.0

- **O relatório só sai do `relatorio.py`**: o guardião bloqueia Write/Edit em `.sentinela/auditorias/` (`hook-escrita`, PreToolUse) e o `hook-fim` recusa relatório sem `gerado_por: relatorio.py` ou com `.sentinela/auditoria.json` inválido. `guardiao.py verificar` também exige o `gerado_por`. Sai o `hook-relatorio` (PostToolUse), que ficou sem uso.
- **Áreas e rótulos numa fonte só**: `relatorio.py` lê de `references/papeis.json` (campo `rotulo_area` de cada etapa) em vez de ter a lista no código.

## 2.11.0

- **Relatório gerado a partir de dados (`relatorio.py`)**: o agente grava `.sentinela/auditoria.json` e `relatorio.py montar` valida e escreve o markdown. Nota geral (peso 2 em Arquitetura, Simplicidade, Testes e Observabilidade; CRITICAL limita a 6), contagens por criticidade e nível, "fora das áreas escolhidas", "Corrigir já", limite de LOW, evolução contra a auditoria anterior e o `.achados.json` saem do script, da mesma fonte; antes, o modelo escrevia tudo à mão e cabeçalho e `.achados.json` podiam divergir. Etapa fora das áreas marcada como executada é recusada.
- **`requirements-dev.txt`**: dependências de desenvolvimento do próprio sentinela (pytest, pyyaml, ruff), usadas pela CI.

## 2.10.0

- **Guardião (`guardiao.py`)**: cão de guarda determinístico, sem custo de API. Hooks do plugin: `hook-skill` (PreToolUse em Skill/Read) bloqueia skill do sentinela fora das áreas escolhidas nesta execução; `hook-relatorio` (PostToolUse) confere o relatório salvo em `.sentinela/auditorias/`; `hook-fim` (SubagentStop) não deixa o agente sentinela encerrar sem relatório ou com relatório incompleto (bloqueia uma vez, depois libera e registra). `guardiao.py verificar` serve também para Kiro e CI. Fora do `--dev` (que tem os gates do `estado.py`); `SENTINELA_GUARDIAO=0` desliga.
- **`check-deps.py` lê imports com `ast`**: import tardio numa função não reprova quando o mesmo arquivo confere o pacote com `try/except ImportError` em outro ponto; `httpx` conta como usado com o `TestClient` do FastAPI/Starlette. Corrige: pacotes começando com `http` (`httpx`, `httpcore`, `httplib2`) eram ignorados no `requirements.txt`.
- **`codekb.py metricas`**: arquivo citado pelo caminho ou pelo nome (subprocess, importlib, hooks, CI) conta como uso e, em teste, como testado; antes, scripts rodados assim saíam como órfãos e sem teste.
- **`check-deps.py` em monorepo**: cada arquivo é conferido contra os manifestos da própria pasta e das de cima (a raiz do workspace vale para todos; o pacote irmão, não; `requirements/` vale para a pasta de cima, e qualquer `.txt` dentro dela conta como manifesto). Antes, o manifesto de um pacote satisfazia o import de outro. Arquivos sem manifesto acima aparecem em "Não conferidos".
- **CI roda o sentinela no próprio repositório** (`check-deps.py`, `codekb.py regras` e `metricas`); cada alarme falso achado vira teste de regressão.

## 2.9.1

- **Menu `/` só com `/sentinela:sentinela`**: as outras skills ganharam `user-invocable: false`; o agente e o modelo continuam carregando cada uma, e o pedido em texto também funciona.

## 2.9.0

- **Ciclos entre módulos reprovam sempre**: `codekb.py regras` acusa ciclo (A depende de B, que depende de A) com o arquivo de cada lado, mesmo sem `arquitetura.yml`; sem o arquivo e sem ciclo, sai com 0 (o hook de pre-commit não trava projetos sem regras).
- **Métricas de acoplamento com histórico**: `codekb.py metricas` mostra, por módulo, quem depende dele (Ca), de quem ele depende (Ce) e a instabilidade, além de módulos órfãos (provável código morto) e sem teste, comparados com a base anterior (`.sentinela/codekb/historico.jsonl`, gravado a cada `gerar`). O inventário ganhou a tabela.
- **`codekb.py propor-regras [--gravar]`**: rascunho do `arquitetura.yml` a partir do código atual; dependências suspeitas (núcleo dependendo de fora, aplicação dependendo de borda, ciclos) ficam de fora e comentadas.
- **`check-deps.py`**: pacote importado e não declarado reprova; declarado e não usado vira aviso (Python e JS/TS, sem rede; imports opcionais em `try` e ferramentas de linha de comando não contam). Hook de pre-commit `sentinela-deps` e passo na CI sem IA.
- **`release.sh X.Y.Z`**: atualiza versões, CHANGELOG (`## Não lançado` vira a versão) e tags dos exemplos e roda o teste de consistência; não commita nem cria tag.

## 2.8.0

- **Regras de arquitetura verificadas**: `.sentinela/arquitetura.yml` declara o que pode e o que não pode depender de quê entre módulos (com o motivo ou o ADR); `codekb.py regras` reprova a violação com o arquivo de evidência. Novo hook de pre-commit `sentinela-arquitetura` e passo na CI sem IA.
- **ADRs verificados**: `adr.py verificar` reprova ADR aceito sem forma de verificar (regra em `arquitetura.yml` que o cite, ou teste/script existente em "Como verificar").
- **Gates por script** para os artefatos de desenho: `check-ameacas.py` (diagrama com fronteira, STRIDE válido, risco alto com mitigação ligada a R/CA do spec ou aceite) e `check-migracao.py` (seções, expandir → migrar → verificar → contrair, volta, contração separada).
- **Validação sem custo**: `evals/validar.py` roda os scripts sobre o projeto de exemplo e confere contra o gabarito (9 itens por script, 5 exigem o modelo). Três padrões novos no `varrer.py`: JWT sem verificar assinatura (`back-004`), mass assignment (`back-010`) e headers/segredos em log (`eng-020`).
- **Teste de consistência de versão**: `plugin.json`, `marketplace.json`, topo do CHANGELOG e tags citadas nos exemplos.
- **Instruções mais curtas**: relatório final, auditoria `--diff` e detalhes dos perfis foram para `references/` e só são lidos quando usados (agente de ~2.750 para ~2.000 palavras).

## 2.7.0

Ideias do Caveman (JuliusBrussee/caveman, Apache-2.0), reescritas em português; créditos em `NOTICE`.

- **Disciplinas de execução** (`references/disciplinas.md`): correção cirúrgica (bugfix), refatoração segura (refactor), construção enxuta (feature/express, etapa 5), migração e verificar e parar (etapa 6), cada uma com a prova e o ponto de parada; mensagem de commit sugerida no relatório final.
- **Perfil `migracao`** (1 2 4 5 6, revisão independente nas etapas 2 e 4): plano de ida e volta, expandir → migrar → verificar → contrair, contração destrutiva só com pedido explícito, nunca roda migração contra banco.
- **`pr-review --curto`**: uma linha por apontamento (`arquivo:L<linha>: nível: problema. correção.`), parágrafo normal para segurança e arquitetura.
- Removidos os evals e o exemplo de CI que usavam API paga; o projeto de exemplo continua para os testes.

## 2.6.0

Ideias do AI-DLC (awslabs/aidlc-workflows, MIT-0) adaptadas, com foco em arquitetura e engenharia antes do código.

- **Revisão independente** (skill `revisor-independente`): um subagente que não escreveu o artefato revisa contrato, modelo de ameaças, modelagem, desenho de infraestrutura e propostas de arquitetura, sem ver o raciocínio de quem escreveu; até 3 rodadas, veredito PRONTO/NÃO PRONTO. `estado.py revisar` registra e exige a revisão nas etapas de desenho (feature: 3 e 4; infra: 2 e 4; security-patch: 4); pendências após 3 rodadas exigem aprovação do usuário.
- **Congelamento**: depois da revisão, `estado.py` guarda o hash dos artefatos; o hook bloqueia editá-los e o avanço é recusado se mudarem. `estado.py descongelar` quando o usuário pedir mudança.
- **Volta controlada**: `estado.py voltar <slug> 4|5 "<causa>"`, no máximo 3 por feature.
- **Perfis** `security-patch` (1 4 5 6) e `infra` (1 2 4 5 6).
- **Linha de status**: `estado.py statusline` (feature, etapa, aguardando aprovação, congelado).
- **ADR**: skill `registrar-decisao` e `adr.py` (pasta e estilo detectados, numeração sem reuso, índice, substituição).
- **Modelagem de ameaças STRIDE** (skill `modelagem-ameacas`, `ameacas.md` na etapa 3), **requisitos não funcionais medíveis** (skill `requisitos-nfr`, `RNF` no spec) e **revisão Well-Architected** (skill `revisao-well-architected`).
- **Base de conhecimento do repositório**: skill `base-de-conhecimento` e `codekb.py` (inventário, dependências entre módulos, rotas; `status` mostra a deriva arquitetural desde a última base).
- **Casos de canto**: `references/casos-de-canto.md`, varrido pelo `grill-me` (cada condição vira critério, suposição ou fora de escopo).
- **Rastreabilidade**: `check-trace.py` reprova RNF sem número ou verificação e rota do OpenAPI sem `x-requisitos`; avisa afirmação do diagnóstico sem origem e conta suposições; `--spec` para as etapas 2 e 3.
- **Memória em três níveis**: `memoria.py` (organização, time, projeto; `[obrigatório]` da organização não é substituído).
- **Ponte com o AI-DLC**: `ponte-aidlc.py detectar|requisitos|cobertura` lê `aidlc/` (só leitura): requisitos aprovados viram fonte do spec e a auditoria confere GAP/ORPHAN e ids sem teste.

## 2.5.0

- **Arquitetura e engenharia antes de código**: todo achado tem nível (arquitetura, engenharia, código); ordem de execução 0 → 9 → 8 → 4 → 7 → 5 → 13 → 1 → 2 → 3 → 6 → 10 → 12 → 11; sintomas repetidos viram um achado na causa; relatório com "2a. Arquitetura e engenharia" antes de "2b. Código", visão estrutural sempre no resumo e peso dobrado para arquitetura, simplicidade, testes e observabilidade na nota geral. Exceção: falha de código explorável continua no topo. `pr-review` e o steering seguem a mesma ordem.
- `varrer.py`: 39 padrões automáticos dos catálogos (`verificacoes/padroes.json`, cada um com exemplo positivo e negativo testados) geram candidatos com `arquivo:linha` antes da análise do modelo; filtra por áreas, `--diff`, severidade; reprova em HIGH por padrão.
- `.sentinela/ignore.yml` aceita `id` do catálogo: com ele, os scripts e a CI também respeitam o aceite (CRITICAL continua reprovando). `aceitos.py validar|listar` confere o arquivo.
- SARIF 2.1.0: `varrer.py --sarif` e `sarif.py` (achados confirmados do agente, gravados em `.sentinela/auditorias/<data>.achados.json`).
- Sem IA: hooks de pre-commit (`.pre-commit-hooks.yaml`) e `examples/ci-sem-ia.yml` com upload para o code scanning.
- Catálogo e padrões próprios do projeto em `.sentinela/verificacoes/`.
- Relatório: candidatos descartados contados, seção de aceitos e ids resolvidos/recorrentes entre auditorias.

## 2.4.0

- Catálogo de **50 verificações por área** (350 no total) em `references/verificacoes/<área>.md`: id, tema, severidade padrão e como detectar. O agente percorre o catálogo das áreas escolhidas, cita o id em cada achado e resume por área quantas se aplicaram e quantas tiveram achado. `papeis.py verificacoes <áreas> [--sev]` lista os itens.
- Scripts novos: `check-design-tokens.py` (valores visuais fora dos tokens), `check-i18n.py` (traduções), `check-workflows.py` (segurança do GitHub Actions) e `check-secrets.py` (segredos versionados), ligados às áreas Frontend, UI/UX, QA, DevOps, Engenheiro e Backend.

## 2.3.0

### Áreas (papéis) escolhidas no `/sentinela`
- Ao rodar `/sentinela`, um seletor com seleção múltipla (AskUserQuestion; no Kiro, lista numerada) pergunta as áreas: Engenheiro de software, Arquiteto de software, Desenvolvedor backend, Desenvolvedor frontend, UI/UX, QA e DevOps. Só as etapas, skills e ferramentas das áreas marcadas são usadas.
- `references/papeis.json` (fonte única) e `papeis.py` (menu, lista, resolver, salvar, salvo). `--papeis=<ids>` e `--todos` pulam o seletor; a última seleção fica em `.sentinela/papeis.json` para CI e subagente.
- Skills novas `ux-auditor` (etapa 12) e `devops-auditor` (etapa 13, só análise estática: nunca aplica IaC, nem fala com nuvem, cluster ou registry).
- Relatório: áreas escolhidas no resumo, etapas fora das áreas listadas à parte, notas de UX e DevOps, propostas de arquitetura só com a área Arquiteto; histórico compara só as áreas em comum.
- `--dev`: as áreas acrescentam as validações da Etapa 6 (`dev_validacao`).

## 2.2.0

### Pipeline `--dev` aplicado por script e hooks
- `estado.py`: máquina de estados do `--dev` (init, gate, pedir-aprovacao, aprovar, pular, avancar, status, relatorio). O avanço só acontece com gate aprovado e, nas etapas 1 a 3, com resposta do usuário registrada depois do pedido (hooks `UserPromptSubmit` e `PostToolUse` em `AskUserQuestion`).
- Perfis `--perfil=feature|express|bugfix|refactor` (`--skip-grill` = `express`).
- `guard-escrita.py`: hook que bloqueia escrita de código fora de `.sentinela/` nas etapas 1 a 3 (Write/Edit e Bash: `>`, `tee`, `cp`/`mv`, `sed -i`, `git checkout`...).
- `check-trace.py`: gate de rastreabilidade requisito (`R1`) → critério (`CA1 (R1)`) → teste.
- Trilha de auditoria `.sentinela/audit.jsonl` e aprendizados em `.sentinela/aprendizados.md`.

### Contrato de API
- `check-openapi-diff.py`: quebra de contrato contra a base (merge-base, via `git worktree`) ou `--base-arquivo`; `oasdiff` se instalado, senão comparação interna; `--rota`, `--json` e mapa de consumidores `api-consumers.yaml`. Entra no `--diff` (quebra = HIGH) e no gate final do `--dev` (`Quebra de contrato aceita` no spec).

### Steering e mentorias
- Steering do sentinela (`skills/sentinela/references/steering.md`): persona de mentor com perfil em `~/.mentor-agent/profile.json` (`perfil.py`), roteamento das mentorias e regras fixas. Claude Code: hook `SessionStart` (só em repositório git; `SENTINELA_STEERING=0|sempre`) ou import no `~/.claude/CLAUDE.md` pelo `install.sh`. Kiro: `<kiro>/steering/sentinela.md`.
- Com outro estilo de resposta ativo (ex.: respostas curtas), ele manda na forma; a persona fica no nome e no porquê de achados bloqueantes.
- Skills novas: `verificar-impacto`, `debug-socratico`, `pr-review`, `caderno-evolucao`.

### Robustez e manutenção
- `block-db.sh` lê o payload com `python3` quando não há `jq` (antes deixava tudo passar).
- `doctor.sh`: dependências, instalações desatualizadas ou duplicadas e estado de `.sentinela/`.
- Testes dos scripts e hooks (`tests/`, pytest), `ruff.toml` e CI (`.github/workflows/ci.yml`: ruff, shellcheck, testes, paridade com `oasdiff`).
- Evals novos: `gate-escrita`, `dev-para-na-aprovacao`, `mentoria-debug`, `mentoria-pr-review`.

## 2.0.0
- Versão inicial publicada: auditoria completa e `--diff`, `--fix`, `--dev`, hook de bloqueio de banco, instaladores para Claude Code e Kiro.
