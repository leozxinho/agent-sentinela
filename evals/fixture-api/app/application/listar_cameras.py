import os

from app.domain.camera import CameraModel


def listar_cameras(session):
    limite = int(os.environ.get("LIMITE", "0"))
    query = session.query(CameraModel)
    return query.limit(limite).all() if limite else query.all()  # sem paginação, ORM vazando
