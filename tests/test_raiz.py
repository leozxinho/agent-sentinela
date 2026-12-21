"""P1.1: estado.py acha a raiz (.sentinela/ acima, senão raiz do git, senão cwd)."""
import json
import subprocess

from conftest import rodar


# ------------------------------------------------------------------ P1.1 raiz
def test_subpasta_usa_o_sentinela_da_raiz(projeto):
    sub = projeto / "app" / "api"
    sub.mkdir(parents=True)
    assert rodar("estado.py", "init", "f", cwd=sub).returncode == 0
    assert (projeto / ".sentinela" / "f" / "estado.json").is_file()
    assert not (sub / ".sentinela").exists()
    assert "Feature: f" in rodar("estado.py", "status", "f", cwd=sub).stdout


def test_sem_sentinela_usa_a_raiz_do_git(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    sub = tmp_path / "pacote"
    sub.mkdir()
    assert rodar("estado.py", "init", "f", cwd=sub).returncode == 0
    assert (tmp_path / ".sentinela" / "f" / "estado.json").is_file()


def test_sem_git_nem_sentinela_usa_o_diretorio_atual(tmp_path):
    assert rodar("estado.py", "init", "f", cwd=tmp_path).returncode == 0
    assert (tmp_path / ".sentinela" / "f" / "estado.json").is_file()


def test_revisar_de_subpasta_grava_caminho_relativo_a_raiz(projeto):
    sub = projeto / "app"
    sub.mkdir()
    (sub / "dominio.py").write_text("x = 1\n")
    rodar("estado.py", "init", "f", "--perfil", "security-patch", cwd=projeto)
    rodar("estado.py", "gate", "f", "ok", "--manual", "x", cwd=projeto)
    rodar("estado.py", "pedir-aprovacao", "f", "x", cwd=projeto)
    rodar("estado.py", "hook-turno", entrada={"cwd": str(projeto)}, cwd=projeto)
    rodar("estado.py", "aprovar", "f", "ok", cwd=projeto)
    rodar("estado.py", "avancar", "f", cwd=projeto)
    rodar("estado.py", "gate", "f", "ok", "--manual", "x", cwd=projeto)
    r = rodar("estado.py", "revisar", "f", "pronto", "ok", "dominio.py", cwd=sub)
    assert r.returncode == 0, r.stdout
    e = json.loads((projeto / ".sentinela" / "f" / "estado.json").read_text())
    assert list(e["etapas"]["4"]["revisao"]["arquivos"]) == ["app/dominio.py"]
