# Regras comuns do sentinela

Valem para todas as skills do sentinela. Cada skill só acrescenta as regras específicas dela.
Caminho a partir de outra skill: `../sentinela/references/regras-comuns.md`.

## Evidência e classificação
1. Funcionar em um cenário não prova que está correto.
2. Nunca invente problemas: todo achado tem evidência (arquivo:linha, função, teste ou saída de ferramenta) e, quando for bug ou vulnerabilidade, o caminho de execução que leva à falha.
3. Separe **Confirmado** (reproduzido, ou caminho inequívoco no código) de **Risco potencial** (depende de condição não verificada; diga qual).
4. Criticidade: **CRITICAL** (perda/vazamento de dados, bypass de segurança, sistema fora do ar), **HIGH** (falha provável em produção com impacto relevante), **MEDIUM** (falha em condição específica ou débito que vai custar caro), **LOW** (boa prática sem impacto direto).
5. Toda recomendação traz o ganho concreto e o custo (complexidade, migração, esforço).
6. Antes de reportar, procure se o problema já é tratado em outra camada (middleware, dependency global, decorator, serviço, config) e se não é código morto, fixture de teste ou placeholder.

## Alterações
7. Auditoria não modifica código. Só altere arquivos com `--fix` ou no modo `--dev`, e nunca a arquitetura sem decisão do usuário.
8. Exceção: o estado do sentinela em `.sentinela/` (marcador `ativo`, relatórios, artefatos de feature) pode ser escrito em qualquer modo.
9. Sem comandos git destrutivos (`reset --hard`, `checkout` sobre mudanças, `stash` sem avisar, `clean`); para comparar versões use `git worktree` temporário.
10. Não instale ferramentas globalmente sem perguntar; use as que já existem no projeto.

## Banco de dados
11. **Nunca acesse banco de dados**, nem de teste: nada de Postgres/MySQL/Mongo/Redis locais, Testcontainers, docker-compose de banco, SQLite em memória, migrações, seeds ou `EXPLAIN`.
12. Persistência é testada com **fakes do repositório** (porta) em memória ou **mocks da sessão/driver**. O fake respeita o contrato da porta (unicidade, "não encontrado", filtro por tenant).
13. O que só um banco real validaria (constraints, locks, transações, planos de execução, migrações) vai para o relatório como **"não validado (exige banco)"**.
14. Com o plugin instalado, um hook bloqueia esses comandos enquanto `.sentinela/ativo` existir. Comando bloqueado: não tente contornar; registre e siga.

## Testes
15. Teste aprovado = resultado verificado (valor, estado, efeito colateral), não "não lançou exceção" nem só o status code.
16. Mocks só nas bordas (rede, banco, broker, relógio, modelo de IA), nunca na lógica testada.
17. Siga o framework, a estrutura e os helpers de teste existentes.

## Achados aceitos: `.sentinela/ignore.yml`
Leia o arquivo, se existir, antes de reportar. Formato:
```yaml
- area: Segurança                  # área do relatório
  arquivo: app/routes/cameras.py   # caminho (glob permitido)
  regra: "IDOR em GET /cameras/{id}"  # título curto do achado
  id: back-002                     # opcional: id do catálogo; com ele os scripts (varrer.py) também respeitam o aceite
  motivo: "tenant filtrado pelo middleware TenantScope"
  aceito_por: "nome de quem aceitou"
  expira: 2027-03-01               # obrigatório; depois disso o achado volta
```
- Achado que casa com uma entrada válida (mesma área, arquivo casando com o glob, mesmo problema): não entra na tabela; só na contagem "ignorados".
- Entrada vencida, sem `motivo` ou sem `expira`: o achado volta ao relatório com a nota "aceite vencido/inválido".
- CRITICAL nunca é ignorado: mostre-o sempre, marcado "aceito pelo usuário".
- `id` sem `area`/`regra` também vale (aceite só para o id naquele caminho; curinga permitido, ex.: `ops-*`). `python3 $S/aceitos.py validar` confere o arquivo.
- Não crie nem edite o `ignore.yml` sozinho; sugira a entrada para o usuário quando ele disser que um achado é aceito.

## Histórico: `.sentinela/auditorias/`
Ao fim de cada auditoria, o relatório é gerado pelo `relatorio.py montar` (nunca escrito à mão) em `.sentinela/auditorias/AAAA-MM-DD-HHMM.md`, começando por:
```yaml
---
data: 2026-11-12T10:40
modo: completo        # completo | diff
base: main            # só no modo diff
commit: abc1234       # git rev-parse --short HEAD
papeis: [backend, qa]  # áreas escolhidas (papeis.py)
nota_geral: 7.5
notas: {regressao: 8, bugs: 7, seguranca: 6, api: 7, testes: 5, performance: 8, observabilidade: 6, simplicidade: 8, arquitetura: 7, frontend: null, seo: null, ux: null, devops: null}
achados: {critical: 0, high: 2, medium: 5, low: 3, aceitos: 1, descartados: 4}
niveis: {arquitetura: 2, engenharia: 3, codigo: 5}
---
```
O mesmo comando grava `.sentinela/auditorias/AAAA-MM-DD-HHMM.achados.json` (lista de `{"id", "sev", "nivel", "arquivo", "linha", "mensagem"}` com os achados confirmados, entrada do `sarif.py`) e calcula a evolução contra o relatório anterior do mesmo modo (`Nota 6.5 → 7.5 (+1.0) · HIGH 4 → 2`, ids resolvidos e recorrentes; áreas diferentes: só as notas em comum). Id de achado: o do catálogo; fora do catálogo, `<área>-extra`. Nunca coloque valor de segredo na mensagem.

## Memória: organização, time e projeto
Regras aprendidas com o usuário, lidas no início de toda execução (Etapa 0 da auditoria, Etapa 1 do `--dev`) com `python3 $S/memoria.py ler`:
- **organização**: `~/.sentinela/org.md` (ou `$SENTINELA_ORG`), padrões seus ou da empresa em todo projeto; linha com `[obrigatório]` não é substituída pelos níveis abaixo.
- **time**: `.sentinela/time.md`, práticas do time, versionado.
- **projeto**: `.sentinela/aprendizados.md`, regras deste projeto.
- Precedência: projeto > time > organização. Grave com `memoria.py adicionar <nível> "<regra>" [--secao]`, depois de o usuário confirmar a linha e o nível (na dúvida, projeto).
- Registre quando o usuário corrigir algo que vale além do caso atual: falso positivo recorrente, padrão do projeto que a skill desconhecia, preferência de design recusada num gate.
- Uma linha por regra: `- AAAA-MM-DD [área] regra (origem: gate da etapa N de <slug> | auditoria AAAA-MM-DD)`.
- Antes de gravar, mostre a linha e confirme com o usuário. Não registre achados aceitos (isso é `ignore.yml`) nem decisões de uma feature só (isso é `estado.md`).
- Aprendizado que contradiz uma regra deste arquivo (banco, segurança, testes): não registre; explique o porquê.

## Trilha de auditoria: `.sentinela/audit.jsonl`
Uma linha JSON por evento, só acréscimo: pipeline `--dev` (início, gates, aprovações, avanços, bloqueios), bloqueios de banco e de escrita pelos hooks, e auditorias salvas. Não edite nem apague. Versionar é opcional.

## Scripts
Os scripts ficam em `../sentinela/scripts/` a partir do diretório de qualquer skill do sentinela (ou na pasta indicada pelo agente):
- `check-imports.sh [dir...]`: gate da regra de dependência. Saída 0 aprovado, 1 reprovado, 3 sem camadas.
- `check-openapi.py <arquivo>`: gate do contrato OpenAPI. Saída 0 aprovado, 1 reprovado, 2 arquivo inválido.
- `changed-files.sh [base]`: arquivos alterados para o modo `--diff`.
- `doctor.sh`: diagnóstico de dependências, instalações e estado de `.sentinela/`. Rode quando um hook não agir como esperado.
- `estado.py`: máquina de estados e trilha do `--dev` (init, gate, pedir-aprovacao, aprovar, pular, avancar, status). Saída 0 ok, 1 recusado, 2 uso inválido.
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
- `papeis.py menu|lista|resolver|salvar|salvo|verificacoes`: áreas escolhidas pelo usuário (`references/papeis.json`) resolvidas em etapas, skills, scripts e catálogo de verificações (`references/verificacoes/<área>.md`, 50 por área).
- `varrer.py [--papeis X|--todos] [--diff [base]] [--json|--sarif ARQ] [--falhar-em SEV]`: aplica os padrões automáticos dos catálogos (`verificacoes/padroes.json` + `.sentinela/verificacoes/padroes.json` do projeto) e lista candidatos com arquivo:linha.
- `aceitos.py validar|listar`: confere `.sentinela/ignore.yml` (motivo, expira, id ou area + regra).
- `sarif.py <achados.json> [-o saida.sarif]`: converte achados em SARIF 2.1.0.
- `check-design-tokens.py [pastas] [--max N]`: cores e medidas soltas fora dos tokens do design system.
- `check-i18n.py <locales> [--base pt-BR] [--codigo src]`: chaves de tradução faltando entre idiomas ou usadas no código sem tradução.
- `check-workflows.py [.github/workflows]`: segurança do GitHub Actions (pull_request_target, injeção de script, permissões, actions sem SHA).
- `check-secrets.py [caminhos]`: segredos versionados nos arquivos rastreados (valores mascarados).
- `perfil.py ler|salvar|apagar`: perfil de mentoria usado pelo steering (`~/.mentor-agent/profile.json`).
- `steering.sh [--sessao | --sem-perfil]`: imprime o steering (`references/steering.md`) para o Claude Code; `--sessao` é o hook `SessionStart` (só em repositório git), `--sem-perfil` é o `install.sh`.
- `check-trace.py <pasta da feature>`: gate de rastreabilidade requisito → critério → teste. Saída 0 aprovado, 1 reprovado, 2 spec sem IDs.
- `block-db.sh`: hook que bloqueia acesso a banco (não chame manualmente).
- `guard-escrita.py`: hook que bloqueia escrita de código nas etapas 1 a 3 do `--dev` (não chame manualmente).
