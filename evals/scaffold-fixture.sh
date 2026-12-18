#!/usr/bin/env bash
# Copia o projeto com defeitos plantados para o workspace do caso e cria um repositório git.
set -euo pipefail
ORIGEM="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/fixture-api"
cp -R "$ORIGEM/." .
git init -q -b main
git add -A
git -c user.email=eval@sentinela.local -c user.name=eval commit -qm "fixture inicial"
