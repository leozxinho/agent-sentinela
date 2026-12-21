import json
import os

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
    # contornos encontrados na revisão: posição de comando além de ; & | ( $(
    "bash -c 'psql -c select'",
    'sh -lc "redis-cli ping"',
    "eval psql",
    "eval 'psql -c 1'",
    "echo x | xargs psql",
    "echo x | xargs -n1 -I{} mysql -e {}",
    "if true; then psql; fi",
    "for i in 1; do mysql; done",
    "{ psql; }",
    "! psql",
    "timeout 5 psql",
    "nice -n 10 pg_dump db",
    "nohup psql &",
    # caminho antes do programa
    "/usr/bin/psql",
    "/usr/lib/postgresql/16/bin/pg_dump db",
    "./node_modules/.bin/prisma migrate deploy",
    # programa guardado em variável
    "P=psql; $P",
    "CLI='/usr/bin/mysql'; $CLI -u root",
    # código inline que só carrega o driver
    "node -e \"require('pg')\"",
    'node -e "import(\\"pg\\")"',
    "node -e \"const { Client } = require( 'pg' ); new Client().connect()\"",
    "python3 -c 'import redis; redis.from_url(\"x\").ping()'",
    "python -c 'from sqlalchemy import text'",
    # driver seguido da aspa que fecha o código
    "python3 -c 'import psycopg2'",
    'python3 -c "import redis"',
    "bash -c \"python3 -c 'import sqlite3'\"",
    "python3 -c 'import os, psycopg2'",
    # código em várias linhas no -c / -e
    "python3 -c '\nimport psycopg2\npsycopg2.connect()\n'",
    'cd app && python3 -c "\nimport os\nfrom sqlalchemy import create_engine\n"',
    "node -e '\nconst { Client } = require(\"pg\")\n'",
    # heredoc e here-string para o interpretador
    "python3 - <<'EOF'\nimport psycopg2\npsycopg2.connect('dbname=x')\nEOF",
    "python3 <<EOF\nimport os, redis\nEOF",
    "cd app && uv run python - <<-\"PY\"\n\tfrom sqlalchemy import text\n\tPY",
    "DB=x python3 -u - arg 2>&1 <<EOF\ntry:\n    import asyncpg\nexcept ImportError: pass\nEOF",
    "cat <<'EOF' | python3 -\nimport pymongo\nEOF",
    "python3 - <<'EOF' | head -5\nx = 1; import sqlite3\nEOF",
    "node <<'EOF'\nconst pg = require('pg')\nEOF",
    "node --input-type=module - <<EOF\nimport pg from 'pg'\nEOF",
    "cat > a.txt <<A\nx\nA\npython3 - <<B\nimport redis\nB",
    "python3 <<< 'import psycopg2'",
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
    # vizinhos dos contornos acima, que não podem virar falso positivo
    "bash -c 'pytest -q'",
    "bash scripts/psql-backup.sh --help",
    "eval \"$(ssh-agent)\"",
    "ls /usr/bin/ | grep psql",
    "git commit -m 'docs: psql e mysql no README'",
    "if [ -f x ]; then echo psql; fi",
    "timeout 5 pytest -q",
    "export PGHOST=localhost",
    "DB_CLIENT=psql_wrapper make test",
    "node -e \"console.log(require('path').sep)\"",
    "node -e \"require('pgp-utils')\"",
    "python -c 'import json; print(1)'",
    "python -c 'import redistools'",
    "python3 - <<'EOF'\nimport json\nprint(1)\nEOF",
    "python3 - <<'EOF'\nimport redistools\n# import redis\nprint('from redis import x')\nEOF",
    "python3 -c '\nimport json\nprint(1)\n'",
    # escrever ou procurar código que usa o driver não abre conexão
    "cat > repo.py <<'EOF'\nimport psycopg2\nEOF",
    "python3 --version; cat > repo.py <<'EOF'\nimport psycopg2\nEOF",
    "python3 -c 'print(1)'\ncat > repo.py <<'EOF'\nimport redis\nEOF",
    "python3 - <<'EOF'\nprint(1)\nEOF\ncat > repo.py <<'EOF'\nimport redis\nEOF",
    "python3 gerar.py <<'EOF'\nimport redis\nEOF",
    "node <<'EOF'\nconsole.log(require('path').sep)\nEOF",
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


def _espioes(tmp_path):
    """jq e python3 falsos que só deixam rastro: o caminho rápido não pode chamá-los."""
    bin_ = tmp_path / "espiao"
    bin_.mkdir()
    rastro = tmp_path / "chamado"
    for nome in ("jq", "python3"):
        f = bin_ / nome
        f.write_text(f"#!/bin/sh\necho {nome} >> '{rastro}'\nexit 0\n")
        f.chmod(0o755)
    return {"PATH": f"{bin_}:{os.environ['PATH']}"}, rastro


def test_caminho_rapido_sem_sentinela_nao_le_payload(tmp_path):
    """P2.8: fora de projeto com .sentinela/, sem subagente sentinela e sem SENTINELA_FORCE, sai sem jq/python."""
    pasta = tmp_path / "proj"
    pasta.mkdir()
    env, rastro = _espioes(tmp_path)
    r = rodar("block-db.sh", entrada=payload("psql", pasta), env=env, cwd=pasta)
    assert r.returncode == 0 and not rastro.exists()


def test_caminho_rapido_nao_pula_projeto_ativo(projeto, tmp_path):
    r = rodar("block-db.sh", entrada=payload("psql", projeto), cwd=tmp_path)
    assert r.returncode == 2


def test_caminho_rapido_nao_pula_cwd_com_escape(projeto, tmp_path):
    """cwd com escape JSON não é lido pelo atalho: cai no caminho completo."""
    p = json.dumps({"tool_input": {"command": "psql"}, "cwd": str(projeto) + "/sub\\\"x"})
    (projeto / 'sub"x').mkdir()
    assert rodar("block-db.sh", entrada=p, cwd=tmp_path).returncode == 2
