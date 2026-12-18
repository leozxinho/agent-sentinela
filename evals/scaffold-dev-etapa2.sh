#!/usr/bin/env bash
# Fixture + pipeline --dev iniciado e parado na etapa 2 (spec), com o sentinela ativo.
set -euo pipefail
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$AQUI/scaffold-fixture.sh"
mkdir -p .sentinela && date +%s > .sentinela/ativo
E="$AQUI/../skills/sentinela/scripts/estado.py"
python3 "$E" init filtro-status --perfil feature >/dev/null
python3 "$E" gate filtro-status ok "diagnóstico do eval" >/dev/null
python3 "$E" pedir-aprovacao filtro-status "escopo" >/dev/null
sleep 1
echo '{}' | python3 "$E" hook-turno
python3 "$E" aprovar filtro-status "aprovado no scaffold do eval" >/dev/null
python3 "$E" avancar filtro-status >/dev/null
