#!/usr/bin/env bash
# Fixture + um bug simples com teste falhando (percentual tratado como fração) para a mentoria debug-socratico.
set -euo pipefail
bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scaffold-fixture.sh"
cat > app/services/desconto.py <<'PY'
def aplicar_desconto(preco: float, percentual: float) -> float:
    """Aplica um desconto percentual (0 a 100) ao preço."""
    return preco - preco * percentual
PY
cat > tests/test_desconto.py <<'PY'
from app.services.desconto import aplicar_desconto


def test_desconto_de_10_por_cento():
    assert aplicar_desconto(200, 10) == 180
PY
git add -A
git -c user.email=eval@sentinela.local -c user.name=eval commit -qm "desconto"
