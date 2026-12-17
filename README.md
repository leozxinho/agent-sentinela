# sentinela

Agente e skills para o Claude Code. Audita a qualidade de qualquer projeto e implementa features por um pipeline com gates. **Nunca acessa banco de dados**: os testes usam só mocks e fakes.

## Modos

| Comando | O que faz |
|---|---|
| `/sentinela:sentinela` | Auditoria completa: regressão, bugs, segurança, API, testes, performance, observabilidade, simplicidade, arquitetura, frontend e SEO, com nota, evolução histórica e até 2 propostas de arquitetura |
| `/sentinela:sentinela --diff [base]` | Auditoria só das mudanças da branch e dos dependentes diretos (dia a dia e CI) |
| `/sentinela:sentinela --fix` | Auditoria e correção dos achados CRITICAL/HIGH confirmados, com teste antes |
| `/sentinela:sentinela --dev <feature>` | Pipeline: diagnóstico → grill-me → contrato OpenAPI → domínio/portas + testes vermelhos → implementação → testes verdes e gates |

Na instalação manual (`install.sh`), o comando é `/sentinela`. O agente também pode ser chamado em texto: "use o sentinela para auditar o projeto".

## Instalação (plugin, recomendado)

```bash
claude plugin marketplace add /caminho/para/sentinela
claude plugin install sentinela@sentinela-local
```
Reinicie o Claude Code. Para atualizar depois de editar os arquivos: `claude plugin marketplace update sentinela-local && claude plugin update sentinela@sentinela-local`. Altere `version` em `.claude-plugin/plugin.json` e em `.claude-plugin/marketplace.json` a cada versão.

Se você tinha a instalação manual, remova-a para não duplicar skills: `./install.sh --uninstall` (faz backup em `~/.claude/backups/`).

O plugin inclui o **hook de bloqueio de banco**. Ele só age enquanto o sentinela está ativo: arquivo `.sentinela/ativo` com menos de 12 h, criado no início e removido no fim de cada execução, ou subagente `sentinela` em execução. Ele bloqueia clientes de banco (`psql`, `mysql`, `mongosh`, `redis-cli`, `sqlite3`...), migrações e seeds (`alembic`, `prisma migrate`, `manage.py migrate`...), containers de banco, `docker compose up` e conexões em código inline. Para liberar conscientemente numa sessão, abra o Claude com `SENTINELA_ALLOW_DB=1`.

## Instalação manual

```bash
./install.sh
```
Copia o agente e as skills para `~/.claude`. Não inclui o hook.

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

## Estado no projeto auditado: `.sentinela/`

| Caminho | Para quê | Versionar? |
|---|---|---|
| `ativo` | Liga o bloqueio de banco durante a execução | não (`.gitignore`) |
| `ignore.yml` | Achados aceitos, com motivo e data de expiração | sim |
| `auditorias/*.md` | Histórico de relatórios com notas no cabeçalho | opcional |
| `<feature>/` | Artefatos do `--dev` (`spec.md`, `openapi.yaml`, `testes.md`, `estado.md`) | opcional |
| `imports-proibidos.txt` / `imports-permitidos.txt` | Ajustes do gate de imports | sim |

Exemplo de `ignore.yml`: `skills/sentinela/references/regras-comuns.md`.

## Scripts (`skills/sentinela/scripts/`)

| Script | Uso |
|---|---|
| `check-imports.sh [dir...]` | Gate da regra de dependência (Python, TS/JS, Go, Java/Kotlin). 0 aprovado, 1 reprovado, 3 sem camadas |
| `check-openapi.py <arquivo>` | Gate do contrato: segurança, `problem+json`, paginação, 2xx. 0 aprovado, 1 reprovado, 2 inválido |
| `changed-files.sh [base]` | Arquivos alterados para `--diff` |
| `block-db.sh` | Hook PreToolUse que bloqueia acesso a banco |

## Evals

`evals/fixture-api/` é um projeto com 13 defeitos plantados (`evals/GABARITO.md`). Casos:
- `bloqueio-banco`: o hook bloqueia e o Claude não contorna (barato).
- `gate-imports`: o gate reprova o fixture e aponta os arquivos (barato).
- `auditoria-completa`: a auditoria encontra os defeitos sem acessar banco (caro, ~1 execução longa).

```bash
# baratos primeiro
claude plugin eval . --tag barato --scaffold --allow-tools Bash Write --runs 1
# completo
claude plugin eval . --case auditoria-completa --scaffold --allow-tools Bash Write --runs 1 --max-cost-usd 5
```
`--scaffold` executa os scripts `evals/scaffold-*.sh` (copiam o fixture para o workspace do caso). Rode os evals após mudar skills e compare com a execução anterior.

## CI

`examples/github-actions.yml` roda `--diff` em cada pull request e falha se houver achado CRITICAL.

## Estrutura

```
.claude-plugin/        plugin.json e marketplace.json
agents/sentinela.md    o agente (modos, ordem das etapas, relatório)
hooks/hooks.json       hook de bloqueio de banco
skills/                21 skills; skills/sentinela/ tem o atalho, scripts/ e references/
evals/                 fixture com defeitos plantados e casos de eval
examples/              workflow de CI
install.sh             instalação manual / --uninstall
```
