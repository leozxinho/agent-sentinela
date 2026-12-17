from dataclasses import dataclass

from sqlalchemy import Column, Integer, String  # infraestrutura dentro do domínio
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class CameraModel(Base):
    __tablename__ = "cameras"
    id = Column(Integer, primary_key=True)
    nome = Column(String)
    url = Column(String)
    condominio_id = Column(Integer, index=False)


@dataclass
class Camera:
    id: int
    nome: str
    url: str
    condominio_id: int
