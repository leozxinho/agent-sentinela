"""P1.4: inteiro inválido nos argumentos sai com código 2, sem traceback."""
import pytest
from conftest import rodar


# ------------------------------------------------------------------ P1.4 inteiros inválidos
@pytest.mark.parametrize("args", [
    ["pular", "f", "abc", "x"],
    ["init", "f", "--from", "abc"],
    ["voltar", "f", "abc", "x"],
])
def test_estado_sem_traceback(projeto, estado, args):
    estado("init", "f")
    r = estado(*args)
    assert r.returncode == 2 and "Traceback" not in r.stderr + r.stdout, r.stderr


@pytest.mark.parametrize("script,args", [
    ("custo.py", ["--ultimas", "abc"]),
    ("check-design-tokens.py", ["--max", "abc"]),
    ("adr.py", ["status", "abc", "aceito"]),
])
def test_outros_scripts_sem_traceback(tmp_path, script, args):
    r = rodar(script, *args, cwd=tmp_path)
    assert r.returncode == 2 and "Traceback" not in r.stderr, r.stderr


def test_timeout_do_gate_invalido_usa_o_padrao(projeto, estado):
    estado("init", "f")
    r = rodar("estado.py", "status", "f", cwd=projeto, env={"SENTINELA_GATE_TIMEOUT": "abc"})
    assert r.returncode == 0


def test_init_from_invalido_em_feature_nova(projeto, estado):
    r = estado("init", "nova", "--from", "abc")
    assert r.returncode == 2 and "Traceback" not in r.stderr
    assert not (projeto / ".sentinela" / "nova").exists()
