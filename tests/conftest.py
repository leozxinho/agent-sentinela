"""Helpers dos testes dos scripts do sentinela. Cada script roda como processo, como nos hooks."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.dont_write_bytecode = True  # não deixar __pycache__ dentro de skills/

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "sentinela" / "scripts"


def rodar(script, *args, entrada=None, cwd=None, env=None):
    caminho = SCRIPTS / script
    cmd = [sys.executable, str(caminho)] if script.endswith(".py") else ["bash", str(caminho)]
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("SENTINELA_")}
    ambiente.update(env or {})
    if isinstance(entrada, dict):
        entrada = json.dumps(entrada)
    return subprocess.run(cmd + [str(a) for a in args], input=entrada, capture_output=True, text=True,
                          cwd=cwd, env=ambiente, timeout=30, check=False)


@pytest.fixture
def projeto(tmp_path):
    """Projeto git vazio com o sentinela ativo."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".sentinela").mkdir()
    (tmp_path / ".sentinela" / "ativo").write_text(f"{int(time.time())}\n")
    return tmp_path


@pytest.fixture
def estado(projeto):
    """Atalho: estado("init", "x") roda estado.py na raiz do projeto."""
    def _estado(*args, entrada=None):
        return rodar("estado.py", *args, entrada=entrada, cwd=projeto)
    return _estado


def responder(projeto):
    """Simula o hook UserPromptSubmit (resposta do usuário)."""
    time.sleep(0.01)
    r = rodar("estado.py", "hook-turno", entrada={"cwd": str(projeto)}, cwd=projeto)
    assert r.returncode == 0


def trilha(projeto):
    arq = projeto / ".sentinela" / "audit.jsonl"
    return [json.loads(linha) for linha in arq.read_text().splitlines()] if arq.exists() else []


def sem_jq_path(tmp_path):
    """PATH com as ferramentas usadas pelo block-db.sh, exceto jq."""
    bin_ = tmp_path / "bin-sem-jq"
    bin_.mkdir()
    for prog in ("bash", "cat", "grep", "date", "head", "tr", "dirname", "python3"):
        alvo = shutil.which(prog)
        if alvo:
            (bin_ / prog).symlink_to(alvo)
    return str(bin_)
