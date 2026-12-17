#!/usr/bin/env bash
# Instalação manual do sentinela em ~/.claude (alternativa ao plugin).
# Recomendado: instalar como plugin (ver README.md), que inclui o hook de bloqueio de banco.
#
# Uso:
#   ./install.sh               instala/atualiza agente e skills em ~/.claude
#   ./install.sh --uninstall   remove a instalação manual (com backup), por exemplo ao migrar para o plugin
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="${CLAUDE_HOME:-$HOME/.claude}"
BK="$DEST/backups/sentinela-$(date +%Y%m%d-%H%M%S)"

backup() { # $1 caminho em DEST, $2 subpasta no backup
  if [ -e "$1" ]; then
    mkdir -p "$BK/$2" && cp -r "$1" "$BK/$2/"
    echo "backup: $BK/$2/$(basename "$1")"
  fi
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
  echo "Pronto. Reinicie o Claude Code."
  exit 0
fi

mkdir -p "$DEST/skills" "$DEST/agents"
for skill in "$DIR"/skills/*/; do
  name="$(basename "$skill")"
  backup "$DEST/skills/$name" skills
  [ -d "$DEST/skills/$name" ] && chmod -R u+w "$DEST/skills/$name" && rm -rf "$DEST/skills/$name"
  cp -r "$skill" "$DEST/skills/$name"
  find "$DEST/skills/$name" -type d -exec chmod 755 {} + -o -type f -exec chmod 644 {} +
  [ -d "$DEST/skills/$name/scripts" ] && chmod 755 "$DEST/skills/$name"/scripts/*
  echo "skill:  $name"
done

backup "$DEST/agents/sentinela.md" agents
rm -f "$DEST/agents/sentinela.md"
install -m 644 "$DIR/agents/sentinela.md" "$DEST/agents/sentinela.md"
echo "agente: sentinela"

if [ -f "$DEST/agents/melhorias.md" ]; then
  mkdir -p "$BK" && mv "$DEST/agents/melhorias.md" "$BK/"
  echo "agente antigo 'melhorias' movido para $BK"
fi

echo
echo "Aviso: a instalação manual NÃO inclui o hook que bloqueia acesso a banco."
echo "Para ter o bloqueio, instale como plugin (README.md) e rode ./install.sh --uninstall."
echo "Pronto. Reinicie o Claude Code."
