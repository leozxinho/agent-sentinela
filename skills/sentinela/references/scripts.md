# Scripts do sentinela

Consulta sob demanda: leia só a linha do script que for usar (`grep -n '<nome>' $S/../references/scripts.md`).

Os scripts ficam em `../sentinela/scripts/` a partir do diretório de qualquer skill do sentinela (ou na pasta indicada pelo agente):
- `check-imports.sh [dir...]`: gate da regra de dependência. Saída 0 aprovado, 1 reprovado, 3 sem camadas.
- `check-openapi.py <arquivo>`: gate do contrato OpenAPI. Saída 0 aprovado, 1 reprovado, 2 arquivo inválido.
- `changed-files.sh [base]`: arquivos alterados para o modo `--diff`.
- `doctor.sh`: diagnóstico de plataforma (Windows sem WSL reprova), dependências (`python3` 3.10+), instalações e estado de `.sentinela/`. Rode quando um hook não agir como esperado.
- `estado.py`: máquina de estados e trilha do `--dev` (init, config teste|contrato, gate (roda as verificações da etapa; `ok --manual "<motivo>"`), pedir-aprovacao, aprovar, pular, avancar, status), `ativar`/`encerrar` (liga e desliga os hooks) e `verificar-trilha` (cadeia de hashes do `audit.jsonl`; aponta a primeira linha alterada). `estado.json` e `turno-usuario` são assinados com HMAC (chave em `~/.sentinela/chave`); assinatura que não confere: recusa e registra `estado_adulterado`. Saída 0 ok, 1 recusado, 2 uso inválido.
- `_comum.py`: módulo comum (chave e HMAC, trilha em cadeia, arquivos de controle); `_comum.py registrar <pasta .sentinela> <evento> [detalhe]` é usado pelo `block-db.sh`.
- `check-openapi-diff.py <contrato> [base] [--base-arquivo arq] [--json]`: quebra de contrato contra a base (merge-base, via git worktree) ou contra outro arquivo. Usa o `oasdiff` se instalado; senão, comparação interna. Lê `api-consumers.yaml` (lista de `rota` + `consumidores`) para dizer quem quebra. `--rota "<MÉTODO /path>"` filtra por rota. Saída 0 sem quebra, 1 quebra, 2 erro.
- `memoria.py ler|adicionar|onde`: memória em três níveis (organização, time, projeto).
- `codekb.py gerar|status|grafo|regras|metricas|propor-regras`: base de conhecimento do repositório (`.sentinela/codekb/`) e deriva arquitetural entre execuções; `regras` reprova ciclo entre módulos sempre e, com `.sentinela/arquitetura.yml`, dependência proibida (0 aprovado, 1 violação ou ciclo, 2 arquivo inválido); `metricas` mostra acoplamento (Ca, Ce, instabilidade), órfãos e módulos sem teste com o histórico; `propor-regras` escreve o rascunho do `arquitetura.yml` (gravar só com o "sim" do usuário).
- `relatorio.py schema | validar <json> | montar <json>`: gera o relatório da auditoria a partir de `.sentinela/auditoria.json` (schema: `relatorio.py schema`). Calcula nota geral, contagens, "fora das áreas", evolução e o `.achados.json`; registra o evento `auditoria` na trilha. JSON inválido: lista os problemas e não grava nada. 0 ok, 1 problemas, 2 uso inválido.
- `guardiao.py verificar <relatorio.md> [--papeis ids]`: confere o relatório da auditoria (gerado pelo `relatorio.py`, seções, nota geral, etapas das áreas citadas, linha 'fora das áreas', evidência em cada achado). No Claude Code também roda por hook: bloqueia skill fora das áreas escolhidas, bloqueia escrever à mão em `.sentinela/auditorias/` e não deixa o agente encerrar sem relatório completo. Desligar: `SENTINELA_GUARDIAO=0`. 0 ok, 1 problemas, 2 uso inválido.
- `check-deps.py [pasta]`: dependências importadas e não declaradas (FALHA) e declaradas e não usadas (AVISO), Python e JS, sem rede.
- `check-ameacas.py <pasta da feature>`: gate do `ameacas.md` (diagrama com fronteira, STRIDE válido, risco alto com mitigação ligada a R/CA do spec ou aceite).
- `check-migracao.py <pasta da feature>`: gate do `migracao.md` (seções, expandir → migrar → verificar → contrair, volta, contração separada).
- `adr.py pasta|lista|novo|status|verificar`: registros de decisão de arquitetura, com numeração e índice; `verificar` reprova ADR aceito sem forma de verificar (regra em `arquitetura.yml` citando o ADR, ou teste/script existente).
- `ponte-aidlc.py detectar|requisitos|cobertura`: lê os artefatos aprovados no AI-DLC (`aidlc/`) e confere a entrega; só leitura.
- `papeis.py menu|lista|resolver [--curto]|salvar|salvo|verificacoes`: áreas escolhidas pelo usuário (`references/papeis.json`) resolvidas em etapas, skills, scripts e catálogo de verificações (`references/verificacoes/<área>.md`, 50 por área).
- `custo.py [--ultimas N] | <transcrito.jsonl>`: consumo de tokens das execuções do agente sentinela no projeto, lido dos transcritos locais do Claude Code (turnos, base fixa, total relido, saída e os resultados de ferramenta que mais pesaram). Sem rede. 0 ok, 2 nenhum transcrito.
- `varrer.py [--papeis X|--todos] [--diff [base]] [--json|--resumo [ARQ]|--sarif ARQ] [--falhar-em SEV]`: aplica os padrões automáticos dos catálogos (`verificacoes/padroes.json` + `.sentinela/verificacoes/padroes.json` do projeto) e lista candidatos com arquivo:linha.
- `aceitos.py validar|listar`: confere `.sentinela/ignore.yml` (motivo, expira, id ou area + regra).
- `sarif.py <achados.json> [-o saida.sarif]`: converte achados em SARIF 2.1.0.
- `check-design-tokens.py [pastas] [--max N]`: cores e medidas soltas fora dos tokens do design system.
- `check-i18n.py <locales> [--base pt-BR] [--codigo src]`: chaves de tradução faltando entre idiomas ou usadas no código sem tradução.
- `check-workflows.py [.github/workflows]`: segurança do GitHub Actions (pull_request_target, injeção de script, permissões, actions sem SHA).
- `check-secrets.py [caminhos]`: segredos versionados nos arquivos rastreados (valores mascarados).
- `perfil.py ler|salvar|apagar`: perfil de mentoria usado pelo steering (`~/.mentor-agent/profile.json`).
- `steering.sh [--sessao | --sem-perfil]`: imprime o steering (`references/steering.md`) para o Claude Code; `--sessao` é o hook `SessionStart` (só em projeto com `.sentinela/` na pasta ou acima), `--sem-perfil` é o `install.sh`.
- `check-trace.py <pasta da feature>`: gate de rastreabilidade requisito → critério → teste. Saída 0 aprovado, 1 reprovado, 2 spec sem IDs.
- `block-db.sh`: hook que bloqueia acesso a banco (não chame manualmente).
- `guard-escrita.py`: hook que bloqueia escrita de código nas etapas 1 a 3 do `--dev` (não chame manualmente).
