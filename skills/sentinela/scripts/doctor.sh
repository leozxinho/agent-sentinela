#!/usr/bin/env bash
# Diagnóstico do sentinela: plataforma (bash, Windows sem WSL), dependências, instalações (plugin, manual,
# Kiro) e estado do projeto atual.
# Uso: doctor.sh            (na raiz do projeto auditado, ou no repositório do sentinela)
# Saída: 0 tudo certo ou só avisos | 1 alguma FALHA
set -u

S="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
falhas=0
ok()    { echo "ok     $*"; }
aviso() { echo "AVISO  $*"; }
falha() { echo "FALHA  $*"; falhas=$((falhas + 1)); }

echo "== Plataforma"
ok "bash ${BASH_VERSION:-?}"
sistema="$(uname -s 2>/dev/null || echo desconhecido)"
case "$sistema" in
  MINGW*|MSYS*|CYGWIN*)
    falha "$sistema: Windows sem WSL não é suportado (hooks em bash, caminhos POSIX, trava de arquivo da trilha). Use o WSL: https://learn.microsoft.com/windows/wsl/install" ;;
  Linux)
    if [ -n "${WSL_DISTRO_NAME:-}" ]; then ok "Linux (WSL: $WSL_DISTRO_NAME)"; else ok "Linux"; fi ;;
  Darwin) ok "macOS" ;;
  *) aviso "$sistema: plataforma não testada (suportadas: Linux, macOS e Windows com WSL)" ;;
esac

echo "== Dependências"
if command -v python3 >/dev/null 2>&1; then
  if python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then ok "python3 $(python3 -c 'import sys; print(sys.version.split()[0])')"
  else falha "python3 $(python3 -c 'import sys; print(sys.version.split()[0])') é antigo: os scripts exigem 3.10 ou mais novo"; fi
else falha "python3 ausente: estado.py, guard-escrita.py e os gates não funcionam"; fi
if command -v jq >/dev/null 2>&1; then ok "jq"
elif command -v python3 >/dev/null 2>&1; then ok "jq ausente; os hooks usam python3"
else falha "sem jq e sem python3: o hook de banco NÃO bloqueia nada (deixa passar sem ler o payload)"; fi
if python3 -c 'import yaml' 2>/dev/null; then ok "PyYAML"
else aviso "PyYAML ausente: check-openapi.py só lê contrato em JSON (pip install pyyaml)"; fi
command -v git >/dev/null 2>&1 && ok "git" || aviso "git ausente: --diff, --fix e a trilha (commit) não funcionam"
if command -v oasdiff >/dev/null 2>&1; then ok "oasdiff $(oasdiff --version 2>/dev/null | awk '{print $NF}')"
else aviso "oasdiff ausente: check-openapi-diff.py usa a comparação interna (menos regras)"; fi

echo "== Instalações"
# Repositório do sentinela de onde este script veio (se for o caso), para comparar cópias instaladas.
REPO=""
[ -f "$S/../../../.claude-plugin/plugin.json" ] && REPO="$(cd "$S/../../.." && pwd)"
versao() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1])).get("version", "?"))' "$1" 2>/dev/null; }
[ -n "$REPO" ] && ok "repositório: $REPO (versão $(versao "$REPO/.claude-plugin/plugin.json"))"

compara() { # $1 rótulo, $2 pasta de scripts instalada
  [ -n "$REPO" ] || return 0
  if diff -rq "$REPO/skills/sentinela/scripts" "$2" >/dev/null 2>&1; then ok "$1: scripts iguais aos do repositório"
  else aviso "$1: scripts diferentes dos do repositório ($2); reinstale/atualize"; fi
}

plugin_dir="$(find "$HOME/.claude/plugins" -type d -path '*/skills/sentinela/scripts' 2>/dev/null | sort -V | tail -1)"
if [ -n "$plugin_dir" ]; then
  raiz_plugin="$(cd "$plugin_dir/../../.." && pwd)"
  ok "plugin Claude Code: $raiz_plugin (versão $(versao "$raiz_plugin/.claude-plugin/plugin.json"))"
  compara "plugin" "$plugin_dir"
  if ! grep -q 'steering.sh' "$raiz_plugin/hooks/hooks.json" 2>/dev/null; then
    aviso "plugin sem os hooks novos (guard-escrita, steering): claude plugin update sentinela@sentinela-local"
  fi
  if grep -qF '# sentinela: steering' "$HOME/.claude/CLAUDE.md" 2>/dev/null; then
    aviso "steering carregado duas vezes (hook do plugin e import no ~/.claude/CLAUDE.md): ./install.sh --uninstall"
  fi
else
  aviso "plugin Claude Code não encontrado em ~/.claude/plugins (sem plugin, sem hooks no Claude Code)"
fi
if [ -d "$HOME/.claude/skills/sentinela" ]; then
  if [ -n "$plugin_dir" ]; then aviso "instalação manual em ~/.claude/skills E plugin: skills duplicadas (./install.sh --uninstall)"
  else ok "instalação manual em ~/.claude (sem hooks)"; fi
  if grep -qF '# sentinela: steering' "$HOME/.claude/CLAUDE.md" 2>/dev/null; then ok "steering importado no ~/.claude/CLAUDE.md"
  elif [ -z "$plugin_dir" ]; then aviso "steering não importado no ~/.claude/CLAUDE.md (rode ./install.sh)"; fi
  compara "manual" "$HOME/.claude/skills/sentinela/scripts"
fi
kiro="${KIRO_HOME:-$HOME/.kiro}"
if [ -f "$kiro/agents/sentinela.json" ]; then
  ok "Kiro: $kiro/agents/sentinela.json"
  grep -q 'guard-escrita' "$kiro/agents/sentinela.json" || aviso "agente Kiro sem guard-escrita/userPromptSubmit (versão antiga): rode ./install-kiro.sh"
  compara "Kiro" "$kiro/skills/sentinela/scripts"
fi

echo "== Projeto: $PWD"
if [ ! -d .sentinela ]; then
  ok "sem .sentinela/ (nenhuma execução ainda)"
else
  if [ -f .gitignore ]; then
    for f in ativo atual turno-usuario; do
      git check-ignore -q ".sentinela/$f" 2>/dev/null || aviso ".sentinela/$f não está no .gitignore"
    done
  else
    aviso "sem .gitignore: ignore ao menos .sentinela/ativo, .sentinela/atual e .sentinela/turno-usuario"
  fi
  if [ -f .sentinela/ativo ]; then
    criado="$(head -c 20 .sentinela/ativo | tr -dc '0-9')"
    if [ -n "$criado" ] && [ $(( $(date +%s) - criado )) -ge 43200 ]; then
      aviso ".sentinela/ativo com mais de 12 h (execução anterior não terminou): python3 $(dirname "$0")/estado.py encerrar"
    else
      ok "sentinela ativo agora (bloqueios ligados)"
    fi
  fi
  if [ -f .sentinela/atual ]; then
    slug="$(head -n1 .sentinela/atual | tr -d '[:space:]')"
    if [ ! -f ".sentinela/$slug/estado.json" ]; then
      falha ".sentinela/atual aponta para '$slug', mas .sentinela/$slug/estado.json não existe: rm -f .sentinela/atual"
    else
      python3 "$S/estado.py" status "$slug" | sed 's/^/       /'
    fi
  fi
  if [ -f .sentinela/audit.jsonl ]; then
    if python3 -c 'import json, sys; [json.loads(l) for l in open(sys.argv[1]) if l.strip()]' .sentinela/audit.jsonl 2>/dev/null; then
      ok "audit.jsonl válido ($(wc -l < .sentinela/audit.jsonl | tr -d ' ') eventos)"
    else
      falha "audit.jsonl com linha inválida (foi editado à mão?)"
    fi
  fi
  if [ -f .sentinela/ignore.yml ] && python3 -c 'import yaml' 2>/dev/null; then
    python3 - .sentinela/ignore.yml <<'PY'
import datetime, sys, yaml
itens = yaml.safe_load(open(sys.argv[1])) or []
hoje = datetime.date.today()
ruins = [i for i in itens if not isinstance(i, dict) or not i.get("motivo") or not i.get("expira")]
vencidos = [i for i in itens if isinstance(i, dict) and isinstance(i.get("expira"), datetime.date) and i["expira"] < hoje]
print(f"{'AVISO ' if ruins or vencidos else 'ok    '} ignore.yml: {len(itens)} entradas, {len(vencidos)} vencidas, {len(ruins)} sem motivo/expira")
PY
  fi
fi

echo
[ "$falhas" -eq 0 ] && echo "Diagnóstico: OK" || echo "Diagnóstico: $falhas falha(s)"
[ "$falhas" -eq 0 ]
