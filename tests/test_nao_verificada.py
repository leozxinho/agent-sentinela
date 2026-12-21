"""P0.2: aprovação --nao-verificada só vale em instalação sem hooks e nunca com resposta registrada por hook."""
import os
import subprocess
from pathlib import Path

import pytest
from conftest import REPO, responder, rodar, trilha


@pytest.fixture
def pedida(projeto, estado):
    estado("init", "f")
    estado("gate", "f", "ok")
    estado("pedir-aprovacao", "f", "escopo")
    return projeto


def test_recusa_com_hooks_instalados(pedida, estado):
    r = estado("aprovar", "f", "ok", "--nao-verificada")
    assert r.returncode == 1 and "hooks" in r.stdout
    assert trilha(pedida)[-1]["evento"] == "nao_verificada_recusada"


def test_aceita_em_instalacao_sem_hooks(pedida, estado, sem_hooks):
    assert estado("aprovar", "f", "ok", "--nao-verificada").returncode == 0
    assert trilha(pedida)[-1]["evento"] == "aprovacao_nao_verificada"


def test_recusa_se_o_hook_de_turno_ja_registrou_resposta(pedida, estado, sem_hooks):
    responder(pedida)
    r = estado("aprovar", "f", "ok", "--nao-verificada")
    assert r.returncode == 1 and "turno-usuario" in r.stdout
    assert estado("aprovar", "f", "ok").returncode == 0  # o caminho verificado continua valendo


def test_statusline_e_relatorio_destacam(pedida, estado, sem_hooks):
    estado("aprovar", "f", "ok", "--nao-verificada")
    linha = rodar("estado.py", "statusline", entrada={"cwd": str(pedida)}, cwd=pedida).stdout
    assert "NÃO VERIFICADA" in linha
    rel = estado("relatorio", "f").stdout
    assert "ATENÇÃO" in rel and "etapa 1" in rel


@pytest.mark.parametrize("cmd", ["touch ~/.sentinela/sem-hooks", "echo x > $HOME/.sentinela/sem-hooks"])
def test_agente_nao_cria_o_marcador(projeto, cmd):
    r = rodar("guard-escrita.py", entrada={"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(projeto)})
    assert r.returncode == 2


def instalar(script, *args, **env):
    return subprocess.run(["bash", str(REPO / script), *args], capture_output=True, text=True, timeout=60,
                          env=os.environ | env, check=False)


def test_install_sh_grava_e_remove_o_marcador(tmp_path):
    marca = Path(os.environ["HOME"]) / ".sentinela" / "sem-hooks"
    assert instalar("install.sh", CLAUDE_HOME=str(tmp_path)).returncode == 0
    assert "install.sh" in marca.read_text()
    assert instalar("install.sh", "--uninstall", CLAUDE_HOME=str(tmp_path)).returncode == 0
    assert not marca.exists() or "install.sh" not in marca.read_text()


def test_install_kiro_grava_e_remove_o_marcador(tmp_path):
    marca = Path(os.environ["HOME"]) / ".sentinela" / "sem-hooks"
    assert instalar("install-kiro.sh", KIRO_HOME=str(tmp_path)).returncode == 0
    assert "install-kiro.sh" in marca.read_text()
    assert instalar("install-kiro.sh", "--uninstall", KIRO_HOME=str(tmp_path)).returncode == 0
    assert not marca.exists() or "install-kiro.sh" not in marca.read_text()
