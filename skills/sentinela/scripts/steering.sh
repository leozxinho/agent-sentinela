#!/usr/bin/env bash
# Imprime o steering do sentinela (persona de mentor, roteamento das mentorias e regras fixas).
# - Plugin do Claude Code: hook SessionStart com --sessao (lê o payload no stdin); só injeta se a pasta
#   da sessão for um repositório git, e já traz o perfil lido.
# - Instalação manual: install.sh grava a saída (--sem-perfil) em ~/.claude/sentinela-steering.md,
#   importado pelo ~/.claude/CLAUDE.md.
# SENTINELA_STEERING=0 desliga; SENTINELA_STEERING=sempre injeta também fora de repositório git.
# Uso: steering.sh [--sessao | --sem-perfil]
set -u
modo="${SENTINELA_STEERING:-1}"
[ "$modo" = "0" ] && exit 0
S="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fonte="$S/../references/steering.md"
[ -f "$fonte" ] || exit 0

if [ "${1:-}" = "--sessao" ]; then
  cwd="$(python3 -c 'import json, sys; print(json.load(sys.stdin).get("cwd") or "")' 2>/dev/null)"
  cwd="${cwd:-$PWD}"
  if [ "$modo" != "sempre" ] && ! git -C "$cwd" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    exit 0
  fi
fi

# Sem o frontmatter do Kiro (inclusion: always) e com o caminho real dos scripts.
awk 'NR == 1 && $0 == "---" { fm = 1; next } fm { if ($0 == "---") fm = 0; next } !inicio && $0 == "" { next } { inicio = 1; print }' "$fonte" \
  | sed "s#{{SCRIPTS}}#$S#g"

if [ "${1:-}" != "--sem-perfil" ] && command -v python3 >/dev/null 2>&1; then
  perfil="$(python3 "$S/perfil.py" ler 2>/dev/null)" && printf '\nPerfil atual: %s\n' "$perfil"
fi
exit 0
