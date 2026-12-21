#!/usr/bin/env bash
# Instalação manual do sentinela em ~/.claude (alternativa ao plugin).
# Recomendado: instalar como plugin (ver README.md), que inclui o hook de bloqueio de banco.
#
# Uso:
#   ./install.sh                 instala/atualiza agente, skills e steering em ~/.claude
#   ./install.sh --sem-steering  sem o steering (e remove um instalado antes)
#   ./install.sh --uninstall     remove a instalação manual (com backup), por exemplo ao migrar para o plugin
# Steering: ~/.claude/sentinela-steering.md, importado por uma linha no ~/.claude/CLAUDE.md
# (backup do CLAUDE.md antes de mexer; a linha é marcada e removida no --uninstall).
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="${CLAUDE_HOME:-$HOME/.claude}"
BK="$DEST/backups/sentinela-$(date +%Y%m%d-%H%M%S)"
MARCA="# sentinela: steering (gerado por install.sh)"
IMPORT="@~/.claude/sentinela-steering.md"
[ "$DEST" != "$HOME/.claude" ] && IMPORT="@$DEST/sentinela-steering.md"

backup() { # $1 caminho em DEST, $2 subpasta no backup
  if [ -e "$1" ]; then
    mkdir -p "$BK/$2" && cp -R "$1" "$BK/$2/"
    echo "backup: $BK/$2/$(basename "$1")"
  fi
}

remover_steering() {
  if [ -f "$DEST/CLAUDE.md" ] && grep -qF "$MARCA" "$DEST/CLAUDE.md"; then
    backup "$DEST/CLAUDE.md" .
    grep -vF -e "$MARCA" -e "$IMPORT" "$DEST/CLAUDE.md" > "$DEST/CLAUDE.md.tmp" || true
    mv "$DEST/CLAUDE.md.tmp" "$DEST/CLAUDE.md"
    echo "removido: import do steering no CLAUDE.md"
  fi
  if [ -f "$DEST/sentinela-steering.md" ]; then
    rm -f "$DEST/sentinela-steering.md" && echo "removido: steering"
  fi
}

SEM_STEERING=0
case "${1:-}" in
  --sem-steering) SEM_STEERING=1 ;;
  --uninstall|"") ;;
  *) echo "opção desconhecida: $1" >&2; exit 2 ;;
esac

# Marcador de instalação sem os hooks do plugin: só nela 'estado.py aprovar --nao-verificada' é aceito.
MARCA_SEM_HOOKS="$HOME/.sentinela/sem-hooks"
marcar_sem_hooks() {
  mkdir -p "$(dirname "$MARCA_SEM_HOOKS")"
  grep -qx "$1" "$MARCA_SEM_HOOKS" 2>/dev/null || echo "$1" >> "$MARCA_SEM_HOOKS"
}
desmarcar_sem_hooks() {
  [ -f "$MARCA_SEM_HOOKS" ] || return 0
  grep -vx "$1" "$MARCA_SEM_HOOKS" > "$MARCA_SEM_HOOKS.tmp" || true
  mv "$MARCA_SEM_HOOKS.tmp" "$MARCA_SEM_HOOKS"
  [ -s "$MARCA_SEM_HOOKS" ] || rm -f "$MARCA_SEM_HOOKS"
}

if [ "${1:-}" = "--uninstall" ]; then
  for skill in "$DIR"/skills/*/; do
    name="$(basename "$skill")"
    [ -d "$DEST/skills/$name" ] || continue
    backup "$DEST/skills/$name" skills
    chmod -R u+w "$DEST/skills/$name" && rm -rf "$DEST/skills/$name"
    echo "removida: skill $name"
  done
  if [ -f "$DEST/agents/sentinela.md" ]; then
    backup "$DEST/agents/sentinela.md" agents
    rm -f "$DEST/agents/sentinela.md"
    echo "removido: agente sentinela"
  fi
  remover_steering
  desmarcar_sem_hooks install.sh
  echo "Pronto. Reinicie o Claude Code."
  exit 0
fi

mkdir -p "$DEST/skills" "$DEST/agents"
for skill in "$DIR"/skills/*/; do
  name="$(basename "$skill")"
  backup "$DEST/skills/$name" skills
  [ -d "$DEST/skills/$name" ] && chmod -R u+w "$DEST/skills/$name" && rm -rf "$DEST/skills/$name"
  cp -R "$skill" "$DEST/skills/$name"
  find "$DEST/skills/$name" -type d -exec chmod 755 {} + -o -type f -exec chmod 644 {} +
  [ -d "$DEST/skills/$name/scripts" ] && chmod 755 "$DEST/skills/$name"/scripts/*
  echo "skill:  $name"
done

backup "$DEST/agents/sentinela.md" agents
rm -f "$DEST/agents/sentinela.md"
install -m 644 "$DIR/agents/sentinela.md" "$DEST/agents/sentinela.md"
echo "agente: sentinela"

if [ "$SEM_STEERING" = 1 ]; then
  remover_steering
else
  bash "$DEST/skills/sentinela/scripts/steering.sh" --sem-perfil > "$DEST/sentinela-steering.md"
  echo "steering: $DEST/sentinela-steering.md"
  if ! { [ -f "$DEST/CLAUDE.md" ] && grep -qF "$MARCA" "$DEST/CLAUDE.md"; }; then
    backup "$DEST/CLAUDE.md" .
    { [ -s "$DEST/CLAUDE.md" ] && echo; echo "$MARCA"; echo "$IMPORT"; } >> "$DEST/CLAUDE.md"
    echo "CLAUDE.md: import do steering adicionado ($IMPORT)"
  fi
fi

if [ -f "$DEST/agents/melhorias.md" ]; then
  mkdir -p "$BK" && mv "$DEST/agents/melhorias.md" "$BK/"
  echo "agente antigo 'melhorias' movido para $BK"
fi

marcar_sem_hooks install.sh
echo
echo "Aviso: a instalação manual NÃO inclui o hook que bloqueia acesso a banco."
echo "Para ter o bloqueio, instale como plugin (README.md) e rode ./install.sh --uninstall."
echo "Pronto. Reinicie o Claude Code."
