#!/usr/bin/env bash
# Lista os arquivos alterados para a auditoria incremental (--diff) do sentinela.
# Uso: changed-files.sh [base]
#   base: branch ou commit de comparação. Padrão: merge-base com origin/HEAD, main ou master.
#   Na própria branch base, considera só mudanças não commitadas e arquivos novos.
# Saída: um caminho por linha (só arquivos que ainda existem), sem .sentinela/.
#        Primeira linha em stderr: base usada.
set -u
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "ERRO: não é um repositório git" >&2; exit 2; }

base="${1:-}"
if [ -z "$base" ]; then
  for c in origin/HEAD origin/main origin/master main master; do
    if git rev-parse --verify -q "$c" >/dev/null; then base="$c"; break; fi
  done
fi

ref=""
if [ -n "$base" ]; then
  ref="$(git merge-base HEAD "$base" 2>/dev/null || true)"
  [ "$ref" = "$(git rev-parse HEAD 2>/dev/null)" ] && ref=""
fi
echo "base: ${base:-nenhuma} ${ref:+(merge-base ${ref:0:10})}" >&2

{
  [ -n "$ref" ] && git diff --name-only "$ref"...HEAD
  git diff --name-only HEAD 2>/dev/null || git diff --name-only --cached
  git ls-files --others --exclude-standard
} | sort -u | grep -v '^\.sentinela/' | while IFS= read -r f; do [ -f "$f" ] && echo "$f"; done
exit 0
