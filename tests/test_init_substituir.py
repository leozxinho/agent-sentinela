"""P1.3: init com feature em andamento recusa; --substituir pausa a anterior."""
import json

from conftest import trilha


# ------------------------------------------------------------------ P1.3 init com feature em andamento
def test_init_recusa_com_feature_em_andamento(projeto, estado):
    estado("init", "a")
    r = estado("init", "b")
    assert r.returncode == 1 and "'a'" in r.stdout and "--substituir" in r.stdout
    assert (projeto / ".sentinela" / "atual").read_text().strip() == "a"


def test_init_substituir_pausa_a_anterior(projeto, estado):
    estado("init", "a")
    r = estado("init", "b", "--substituir")
    assert r.returncode == 0, r.stdout
    assert (projeto / ".sentinela" / "atual").read_text().strip() == "b"
    a = json.loads((projeto / ".sentinela" / "a" / "estado.json").read_text())
    assert a["status"] == "pausada"
    assert any(e["evento"] == "pausada" and e["slug"] == "a" for e in trilha(projeto))
    assert estado("init", "a", "--from", "1", "--substituir").returncode == 0  # retoma a pausada
    assert json.loads((projeto / ".sentinela" / "a" / "estado.json").read_text())["status"] == "em_andamento"


def test_init_depois_de_concluida_nao_exige_substituir(projeto, estado):
    estado("init", "a", "--perfil", "express")
    estado("bloquear", "a", "x")
    assert estado("init", "b").returncode == 0
