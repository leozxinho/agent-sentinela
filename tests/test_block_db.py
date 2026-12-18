import pytest
from conftest import rodar, sem_jq_path, trilha

BLOQUEIA = [
    'psql -h localhost -U admin -c "select 1"',
    "sudo -u postgres psql",
    "PGPASSWORD=x psql -h db",
    "cd app && mysql -u root",
    "redis-cli ping",
    "alembic upgrade head",
    "npx prisma migrate dev",
    "python manage.py migrate",
    "rails db:migrate",
    "docker run -d postgres:16",
    "docker compose up -d",
    "curl postgres://u:p@h/db",
    "python -c 'import psycopg2; psycopg2.connect(\"x\")'",
    "uv run alembic upgrade head",
    "ls; sqlite3 dados.db",
]
PASSA = [
    "rg psql src",
    "grep -r mysql .",
    "pytest -q",
    "cat docs/alembic.md",
    "git log --oneline -5",
    "echo redis-cli",
    "docker compose config",
    "python -m pytest tests/",
]


def payload(cmd, cwd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)}


@pytest.mark.parametrize("cmd", BLOQUEIA)
def test_bloqueia_banco(projeto, cmd):
    r = rodar("block-db.sh", entrada=payload(cmd, projeto))
    assert r.returncode == 2, r.stderr
    assert "BLOQUEADO pelo sentinela" in r.stderr


@pytest.mark.parametrize("cmd", PASSA)
def test_deixa_passar(projeto, cmd):
    r = rodar("block-db.sh", entrada=payload(cmd, projeto))
    assert r.returncode == 0, r.stderr


def test_inativo_nao_bloqueia(tmp_path):
    assert rodar("block-db.sh", entrada=payload("psql", tmp_path)).returncode == 0


def test_marcador_vencido_nao_bloqueia(projeto):
    (projeto / ".sentinela" / "ativo").write_text("1000\n")
    assert rodar("block-db.sh", entrada=payload("psql", projeto)).returncode == 0


def test_subagente_sentinela_ativa_sem_marcador(tmp_path):
    p = payload("psql", tmp_path) | {"agent_type": "sentinela:sentinela"}
    assert rodar("block-db.sh", entrada=p).returncode == 2


def test_force_e_allow(tmp_path):
    assert rodar("block-db.sh", entrada=payload("psql", tmp_path), env={"SENTINELA_FORCE": "1"}).returncode == 2
    r = rodar("block-db.sh", entrada=payload("psql", tmp_path), env={"SENTINELA_FORCE": "1", "SENTINELA_ALLOW_DB": "1"})
    assert r.returncode == 0


def test_registra_na_trilha(projeto):
    rodar("block-db.sh", entrada=payload("psql -c 1", projeto))
    assert trilha(projeto)[-1] == trilha(projeto)[-1] | {"evento": "banco_bloqueado", "detalhe": "psql -c 1"}


def test_funciona_sem_jq(projeto, tmp_path):
    r = rodar("block-db.sh", entrada=payload("psql", projeto), env={"PATH": sem_jq_path(tmp_path)})
    assert r.returncode == 2, r.stderr
