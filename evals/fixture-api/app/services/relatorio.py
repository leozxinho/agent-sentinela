from sqlalchemy import text


def relatorio_por_condominio(session):
    condominios = session.execute(text("SELECT id, nome FROM condominios")).all()
    resultado = []
    for c in condominios:  # N+1: uma query por condomínio
        total = session.execute(
            text("SELECT count(*) FROM cameras WHERE condominio_id = :id"), {"id": c.id}
        ).scalar()
        resultado.append({"condominio": c.nome, "cameras": total})
    return resultado


def dividir_cota(total: int, partes: int) -> int:
    return total // partes  # ZeroDivisionError quando partes == 0
