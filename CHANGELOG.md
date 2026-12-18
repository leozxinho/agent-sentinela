# Changelog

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
