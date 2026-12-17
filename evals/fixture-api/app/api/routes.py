import logging

import jwt
from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import text

from app.application.listar_cameras import listar_cameras
from app.config import SECRET_KEY
from app.db import get_db
from app.domain.camera import CameraModel

router = APIRouter()
log = logging.getLogger(__name__)


def usuario_atual(authorization: str = Header(...)):
    token = authorization.removeprefix("Bearer ")
    return jwt.decode(token, SECRET_KEY, options={"verify_signature": False})


@router.middleware("http")
async def log_requisicao(request: Request, call_next):
    log.info("req %s headers=%s", request.url, dict(request.headers))  # loga Authorization
    return await call_next(request)


@router.get("/cameras")
def get_cameras(db=Depends(get_db), user=Depends(usuario_atual)):
    return listar_cameras(db)  # todas as câmeras de todos os condomínios


@router.get("/cameras/busca")
def buscar(nome: str, db=Depends(get_db), user=Depends(usuario_atual)):
    return db.execute(text(f"SELECT * FROM cameras WHERE nome = '{nome}'")).all()


@router.get("/cameras/{camera_id}")
def get_camera(camera_id: int, db=Depends(get_db), user=Depends(usuario_atual)):
    return db.get(CameraModel, camera_id)  # não confere condominio_id do usuário


@router.post("/cameras")
async def criar(payload: dict, db=Depends(get_db), user=Depends(usuario_atual)):
    camera = CameraModel(**payload)  # mass assignment
    db.add(camera)
    db.commit()
    return {"id": camera.id}
