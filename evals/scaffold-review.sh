#!/usr/bin/env bash
# Fixture commitado + mudança NÃO commitada com um bloqueante (rota de exclusão sem autenticação)
# para a mentoria pr-review.
set -euo pipefail
bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scaffold-fixture.sh"
git checkout -qb feat/excluir-camera
cat >> app/api/routes.py <<'PY'


@router.delete("/cameras/{camera_id}")
def excluir(camera_id: int, db=Depends(get_db)):
    camera = db.get(CameraModel, camera_id)
    db.delete(camera)
    db.commit()
    return {"ok": True}
PY
