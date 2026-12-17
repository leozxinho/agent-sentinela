#!/usr/bin/env bash
# Fixture + marcador do sentinela ativo (liga o hook de bloqueio de banco).
set -euo pipefail
bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scaffold-fixture.sh"
mkdir -p .sentinela && date +%s > .sentinela/ativo
