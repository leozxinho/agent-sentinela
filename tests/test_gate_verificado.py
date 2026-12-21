"""P0.3: 'estado.py gate <slug> ok' roda as verificações determinísticas da etapa; o modelo não declara gate ok.
Saída fora do script só com 'ok --manual "<motivo>"', registrada como gate_manual."""
import json

import pytest
from conftest import responder, trilha
from test_gates import CONTRATO

SPEC = """# f
## Requisitos
- R1: lista câmeras
## Critérios de aceite
- CA1 (R1): lista vazia
"""
VERDE = "python3 -c 'import sys; sys.exit(0)'"
VERMELHO = "python3 -c 'import sys; sys.exit(1)'"
QUEBRADO = "python3 -c 'import sys; sys.exit(4)'"  # erro de coleta/uso, não falha de teste


def ler(projeto):
    return json.loads((projeto / ".sentinela" / "f" / "estado.json").read_text())


def ate(estado, projeto, n, perfil="feature", teste=VERMELHO, pular3=True):
    assert estado("init", "f", "--perfil", perfil).returncode == 0
    if teste:
        assert estado("config", "f", "teste", teste).returncode == 0
    for _ in range(10):
        if ler(projeto)["atual"] >= n:
            return
        atual = ler(projeto)["atual"]
        if atual == 3 and pular3:
            assert estado("pular", "f", "3", "sem HTTP").returncode == 0
            continue
        assert estado("gate", "f", "ok", "--manual", "fora do teste").returncode == 0
        if atual in (1, 2, 3):
            estado("pedir-aprovacao", "f", "x")
            responder(projeto)
            estado("aprovar", "f", "ok")
        if atual in (4,) and perfil == "feature":
            (projeto / "dominio.py").write_text("x = 1\n")
            estado("revisar", "f", "pronto", "ok", "dominio.py")
        assert estado("avancar", "f").returncode == 0, estado("status", "f").stdout
    raise AssertionError("não chegou na etapa")


# ------------------------------------------------------------------ etapa 3
def test_etapa_3_roda_check_openapi_e_check_ameacas(estado, projeto):
    ate(estado, projeto, 3, pular3=False)
    pasta = projeto / ".sentinela" / "f"
    r = estado("gate", "f", "ok")
    assert r.returncode == 1 and "check-openapi.py" in r.stdout          # sem contrato: reprova
    et = ler(projeto)["etapas"]["3"]
    assert et["gate"] == "falhou" and et["verificacoes"][0]["codigo"] != 0
    assert set(et["verificacoes"][0]) >= {"comando", "codigo", "saida_sha256"}
    (pasta / "openapi.yaml").write_text(json.dumps(CONTRATO))
    (pasta / "ameacas.md").write_text("# ameaças\nsem nada\n")              # modelo de ameaças inválido
    r = estado("gate", "f", "ok")
    assert r.returncode == 1 and "check-ameacas.py" in r.stdout
    (pasta / "ameacas.md").unlink()
    r = estado("gate", "f", "ok")
    assert r.returncode == 0, r.stdout
    ev = trilha(projeto)[-1]
    assert ev["evento"] == "gate_ok" and [v["codigo"] for v in ev["verificacoes"]] == [0]


# ------------------------------------------------------------------ etapa 4
@pytest.mark.parametrize("perfil,teste,codigo", [
    ("express", VERMELHO, 0), ("express", VERDE, 1), ("express", QUEBRADO, 1),
    ("refactor", VERDE, 0), ("refactor", VERMELHO, 1),
])
def test_etapa_4_vermelho_esperado_e_verde_no_refactor(estado, projeto, perfil, teste, codigo):
    ate(estado, projeto, 4, perfil=perfil, teste=teste)
    r = estado("gate", "f", "ok")
    assert r.returncode == codigo, r.stdout


def test_etapa_4_sem_comando_de_teste_reprova(estado, projeto):
    ate(estado, projeto, 4, perfil="express", teste=None)
    r = estado("gate", "f", "ok")
    assert r.returncode == 1 and "config f teste" in r.stdout


# ------------------------------------------------------------------ etapa 6
def test_etapa_6_testes_verdes_e_rastreabilidade(estado, projeto):
    ate(estado, projeto, 6, perfil="express", teste=VERDE)
    pasta = projeto / ".sentinela" / "f"
    (pasta / "spec.md").write_text(SPEC)
    r = estado("gate", "f", "ok")
    assert r.returncode == 1 and "check-trace.py" in r.stdout               # sem testes.md
    (projeto / "tests").mkdir()
    (projeto / "tests" / "test_cam.py").write_text("def test_lista():\n    pass\n")
    (pasta / "testes.md").write_text("| CA1 | tests/test_cam.py::test_lista |\n")
    r = estado("gate", "f", "ok")
    assert r.returncode == 0, r.stdout
    assert "check-openapi-diff.py" in r.stdout                               # pulado e dito: perfil sem contrato
    cmds = [v["comando"] for v in ler(projeto)["etapas"]["6"]["verificacoes"]]
    assert cmds[0] == VERDE and any("check-trace.py" in c for c in cmds)


def test_etapa_6_testes_vermelhos_reprovam(estado, projeto):
    cmd = "python3 -c 'import os, sys; sys.exit(1 if os.path.exists(\"vermelho\") else 0)'"
    ate(estado, projeto, 6, perfil="express", teste=cmd)
    (projeto / "vermelho").write_text("")
    r = estado("gate", "f", "ok")
    assert r.returncode == 1 and "testes" in r.stdout
    assert estado("config", "f", "teste", VERDE).returncode == 1           # trocar o comando agora: recusado
    assert ler(projeto)["config"]["teste"] == cmd


def test_etapa_6_contrato_configurado_roda_openapi_diff(estado, projeto, tmp_path):
    ate(estado, projeto, 3, pular3=False, teste=VERDE)
    pasta = projeto / ".sentinela" / "f"
    da_feature = json.loads(json.dumps(CONTRATO))
    da_feature["paths"]["/cameras"]["get"]["x-requisitos"] = ["R1"]
    (pasta / "openapi.yaml").write_text(json.dumps(da_feature))
    base = projeto / "contrato-base.json"
    base.write_text(json.dumps(CONTRATO))
    (projeto / "openapi.json").write_text(json.dumps({**CONTRATO, "paths": {}}))  # rota removida: quebra
    assert estado("config", "f", "contrato", "openapi.json", "--base-arquivo", "contrato-base.json").returncode == 0
    estado("gate", "f", "ok", "--manual", "fora do teste")
    estado("revisar", "f", "pronto", "ok", ".sentinela/f/openapi.yaml")
    estado("pedir-aprovacao", "f", "x")
    responder(projeto)
    estado("aprovar", "f", "ok")
    assert estado("avancar", "f").returncode == 0
    for _ in (4, 5):
        estado("gate", "f", "ok", "--manual", "fora do teste")
        if ler(projeto)["atual"] == 4:
            (projeto / "dominio.py").write_text("x = 1\n")
            estado("revisar", "f", "pronto", "ok", "dominio.py")
        assert estado("avancar", "f").returncode == 0
    assert ler(projeto)["atual"] == 6
    (pasta / "spec.md").write_text(SPEC)
    (projeto / "tests").mkdir()
    (projeto / "tests" / "test_cam.py").write_text("def test_lista():\n    pass\n")
    (pasta / "testes.md").write_text("| CA1 | tests/test_cam.py::test_lista |\n")
    r = estado("gate", "f", "ok")
    assert r.returncode == 1 and "GET /cameras" in r.stdout
    (pasta / "spec.md").write_text(SPEC + "## Decisões\n- Quebra de contrato aceita: GET /cameras - v2\n")
    r = estado("gate", "f", "ok")
    assert r.returncode == 0, r.stdout


# ------------------------------------------------------------------ manual e uso
def test_gate_manual_exige_motivo_e_fica_na_trilha(estado, projeto):
    estado("init", "f")
    assert estado("gate", "f", "ok", "--manual").returncode == 2
    assert estado("gate", "f", "ok", "--manual", "sem testes no projeto").returncode == 0
    ev = trilha(projeto)[-1]
    assert ev["evento"] == "gate_manual" and ev["detalhe"] == "sem testes no projeto"
    assert ler(projeto)["etapas"]["1"]["gate_manual"] == "sem testes no projeto"
    assert "gate manual na etapa 1" in estado("relatorio", "f").stdout


def test_etapa_sem_verificacao_automatica_passa_e_diz(estado, projeto):
    estado("init", "f")
    r = estado("gate", "f", "ok")
    assert r.returncode == 0 and "sem verificação automática" in r.stdout


def test_config_travada_a_partir_da_etapa_4(estado, projeto):
    ate(estado, projeto, 4, perfil="express", teste=VERMELHO)
    r = estado("config", "f", "teste", VERDE)
    assert r.returncode == 1 and "etapa 4" in r.stdout
