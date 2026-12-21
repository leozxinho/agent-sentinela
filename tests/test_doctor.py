"""P2.6: doctor.sh confere bash, python3 e jq e reprova Windows sem WSL (Git Bash, MSYS, Cygwin)."""
import os

import pytest
from conftest import rodar


def com_uname(tmp_path, saida):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    falso = bin_ / "uname"
    falso.write_text(f"#!/bin/sh\necho '{saida}'\n")
    falso.chmod(0o755)
    return {"PATH": f"{bin_}:{os.environ['PATH']}"}


def test_mostra_bash_e_plataforma(tmp_path):
    r = rodar("doctor.sh", cwd=tmp_path, env=com_uname(tmp_path, "Linux"))
    assert "== Plataforma" in r.stdout
    assert "ok     bash " in r.stdout and "ok     Linux" in r.stdout


@pytest.mark.parametrize("sistema", ["MINGW64_NT-10.0-19045", "MSYS_NT-10.0", "CYGWIN_NT-10.0"])
def test_windows_sem_wsl_reprova(tmp_path, sistema):
    r = rodar("doctor.sh", cwd=tmp_path, env=com_uname(tmp_path, sistema))
    assert r.returncode == 1 and "WSL" in r.stdout and "FALHA" in r.stdout


def test_wsl_passa(tmp_path):
    r = rodar("doctor.sh", cwd=tmp_path, env=com_uname(tmp_path, "Linux") | {"WSL_DISTRO_NAME": "Ubuntu"})
    assert "ok     Linux (WSL: Ubuntu)" in r.stdout
