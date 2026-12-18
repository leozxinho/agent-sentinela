import importlib.util
import time

import pytest
from conftest import SCRIPTS, responder, rodar, trilha

spec = importlib.util.spec_from_file_location("guard", SCRIPTS / "guard-escrita.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


@pytest.mark.parametrize("cmd, alvos", [
    ("echo a > app/x.py", ["app/x.py"]),
    ("echo a >> app/x.py", ["app/x.py"]),
    ("pytest -q 2>&1 | tail -5", []),
    ("cat > app/y.py <<'EOF'\nprint('it''s')\nEOF\necho ok", ["app/y.py"]),
    ("echo a\ncp x app/z.py", ["app/z.py"]),
    ("sed -i 's/a/b/' app/w.py", ["app/w.py"]),
    ("sed 's/a/b/' app/w.py", []),
    ("sudo -u x tee -a app/t.py", ["app/t.py"]),
    ("nice -n 10 mv a app/b", ["app/b"]),
    ("git status && git diff", []),
    ("git checkout -- app", ["."]),
    ("echo x 2>/dev/null >> .sentinela/f/spec.md", ["/dev/null", ".sentinela/f/spec.md"]),
    ("rg psql src", []),
    ("dd if=a of=app/d bs=1", ["app/d"]),
    ("touch a b", ["a", "b"]),
])
def test_alvos_bash(cmd, alvos):
    assert guard.alvos_bash(cmd) == alvos


@pytest.fixture
def na_etapa(projeto, estado):
    """Feature 'f' parada na etapa pedida (1, 2 ou 4)."""
    def _ir(n):
        estado("init", "f")
        estado("pular", "f", "3", "sem HTTP")
        for _ in [e for e in (1, 2) if e < n]:
            estado("gate", "f", "ok")
            estado("pedir-aprovacao", "f", "x")
            responder(projeto)
            estado("aprovar", "f", "ok")
            estado("avancar", "f")
        return projeto
    return _ir


def escrever(projeto, caminho):
    return rodar("guard-escrita.py", entrada={"tool_name": "Write", "tool_input": {"file_path": caminho},
                                              "cwd": str(projeto)})


def bash(projeto, cmd):
    return rodar("guard-escrita.py", entrada={"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(projeto)})


def test_bloqueia_codigo_na_etapa_1(na_etapa):
    p = na_etapa(1)
    r = escrever(p, "app/x.py")
    assert r.returncode == 2 and "etapa 1" in r.stderr
    assert trilha(p)[-1]["evento"] == "escrita_bloqueada"


def test_permite_sentinela_e_fora_do_projeto(na_etapa, tmp_path_factory):
    p = na_etapa(1)
    assert escrever(p, str(p / ".sentinela" / "f" / "spec.md")).returncode == 0
    assert escrever(p, str(tmp_path_factory.mktemp("fora") / "x.py")).returncode == 0
    assert bash(p, "pytest -q > /tmp/saida.txt").returncode == 0


def test_bloqueia_bash_na_etapa_2(na_etapa):
    p = na_etapa(2)
    assert bash(p, "cat > app/x.py <<'EOF'\nx = 1\nEOF").returncode == 2
    assert bash(p, "git status").returncode == 0


def test_libera_na_etapa_4(na_etapa):
    p = na_etapa(4)
    assert escrever(p, "app/x.py").returncode == 0
    assert bash(p, "echo x > app/x.py").returncode == 0


def test_marcador_vencido_libera(na_etapa):
    p = na_etapa(1)
    (p / ".sentinela" / "ativo").write_text(f"{int(time.time()) - 50000}\n")
    assert escrever(p, "app/x.py").returncode == 0


def test_sem_feature_nao_bloqueia(projeto):
    assert escrever(projeto, "app/x.py").returncode == 0


def test_payload_invalido_nao_bloqueia(projeto):
    assert rodar("guard-escrita.py", entrada="nao e json", cwd=projeto).returncode == 0
