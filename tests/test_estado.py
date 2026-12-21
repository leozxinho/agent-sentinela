import json

from conftest import responder, trilha


def ler(projeto, slug):
    return json.loads((projeto / ".sentinela" / slug / "estado.json").read_text())


def test_fluxo_completo(projeto, estado):
    assert estado("init", "f").returncode == 0
    assert (projeto / ".sentinela" / "atual").read_text().strip() == "f"
    assert "RECUSADO" in estado("avancar", "f").stdout
    estado("gate", "f", "ok")
    assert "RECUSADO" in estado("avancar", "f").stdout          # falta aprovação
    assert "RECUSADO" in estado("aprovar", "f", "ok").stdout     # falta pedido
    estado("pedir-aprovacao", "f", "escopo")
    r = estado("aprovar", "f", "ok")
    assert r.returncode == 1 and "não há resposta do usuário" in r.stdout
    responder(projeto)
    assert estado("aprovar", "f", "ok").returncode == 0
    assert estado("avancar", "f").returncode == 0
    assert ler(projeto, "f")["atual"] == 2


def test_aprovacao_antiga_nao_vale_para_novo_pedido(projeto, estado):
    estado("init", "f")
    responder(projeto)                      # resposta ANTES do pedido
    estado("gate", "f", "ok")
    estado("pedir-aprovacao", "f", "x")
    assert estado("aprovar", "f", "ok").returncode == 1


def test_pedido_exige_gate(estado):
    estado("init", "f")
    assert estado("pedir-aprovacao", "f", "x").returncode == 1


def test_tres_falhas_bloqueiam(projeto, estado):
    estado("init", "f")
    estado("gate", "f", "falhou", "a")
    estado("gate", "f", "falhou", "b")
    r = estado("gate", "f", "falhou", "c")
    assert r.returncode == 1 and "BLOQUEADA" in r.stdout
    assert ler(projeto, "f")["status"] == "bloqueada"
    assert "RECUSADO" in estado("gate", "f", "ok").stdout


def test_pular_so_condicional(projeto, estado):
    estado("init", "f")
    assert estado("pular", "f", "4", "x").returncode == 1
    assert estado("pular", "f", "3", "sem HTTP").returncode == 0
    assert ler(projeto, "f")["etapas"]["3"]["status"] == "pulada"


def test_perfil_express_e_conclusao(projeto, estado):
    estado("init", "f", "--perfil=express")
    e = ler(projeto, "f")
    assert e["perfil_etapas"] == [1, 4, 5, 6] and e["etapas"]["2"]["status"] == "pulada"
    estado("gate", "f", "ok")
    estado("pedir-aprovacao", "f", "x")
    responder(projeto)
    estado("aprovar", "f", "ok")
    estado("avancar", "f")
    assert ler(projeto, "f")["atual"] == 4
    for _ in range(3):
        estado("gate", "f", "ok", "--manual", "mecânica do teste")
        estado("avancar", "f")
    assert ler(projeto, "f")["status"] == "concluida"
    assert not (projeto / ".sentinela" / "atual").exists()
    assert trilha(projeto)[-1]["evento"] == "concluida"


def test_perfil_invalido(estado):
    assert estado("init", "f", "--perfil", "turbo").returncode == 2


def test_init_duplicado_e_reabertura(projeto, estado):
    estado("init", "f")
    assert estado("init", "f").returncode == 1
    estado("gate", "f", "ok")
    estado("pedir-aprovacao", "f", "x")
    responder(projeto)
    estado("aprovar", "f", "ok")
    estado("avancar", "f")
    assert estado("init", "f", "--from", "1").returncode == 0
    e = ler(projeto, "f")
    assert e["atual"] == 1 and e["etapas"]["1"]["status"] == "em_andamento" and "gate" not in e["etapas"]["1"]


def test_aprovacao_nao_verificada_fica_na_trilha(projeto, estado, sem_hooks):
    estado("init", "f")
    estado("gate", "f", "ok")
    estado("pedir-aprovacao", "f", "x")
    assert estado("aprovar", "f", "ok", "--nao-verificada").returncode == 0
    assert trilha(projeto)[-1]["evento"] == "aprovacao_nao_verificada"
    assert ler(projeto, "f")["etapas"]["1"]["verificada"] is False


def test_hook_turno_sem_feature_nao_grava(projeto, estado):
    estado("hook-turno", entrada=json.dumps({"cwd": str(projeto)}))
    assert not (projeto / ".sentinela" / "turno-usuario").exists()


def test_relatorio(projeto, estado):
    estado("init", "f")
    estado("gate", "f", "falhou", "x")
    estado("evento", "auditoria", "completo nota=7")
    r = estado("relatorio")
    assert r.returncode == 0
    assert "gates reprovados por etapa: 1: 1" in r.stdout
    assert "1 auditorias registradas" in r.stdout
    assert "Sem eventos" in estado("relatorio", "outra").stdout
