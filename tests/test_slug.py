"""P0.6: slug validado (^[a-z0-9][a-z0-9-]{0,63}$) em todo comando e no .sentinela/atual lido pelos hooks."""
import pytest
from conftest import gravar_estado, rodar

INVALIDOS = ["../fora", "a/b", "Maiuscula", "-comeca-com-hifen", "com espaco", "x" * 65, "", "a_b", "..", "ç"]


@pytest.mark.parametrize("slug", INVALIDOS)
def test_init_recusa_slug_invalido(projeto, estado, slug):
    r = estado("init", slug)
    assert r.returncode == 2 and "slug inválido" in r.stdout
    assert not (projeto / ".sentinela" / "atual").exists()


@pytest.mark.parametrize("comando", [["status"], ["gate", "ok"], ["config", "teste", "x"], ["pedir-aprovacao", "x"],
                                     ["aprovar", "x"], ["pular", "3", "x"], ["avancar"], ["revisar", "pronto", "x", "a"],
                                     ["descongelar", "x"], ["voltar", "4", "x"], ["bloquear", "x"], ["relatorio"]])
def test_todo_comando_recusa_slug_invalido(projeto, estado, comando):
    r = estado(comando[0], "../fora", *comando[1:])
    assert r.returncode == 2 and "slug inválido" in r.stdout, (comando, r.stdout)


def test_slug_valido_de_64_caracteres(projeto, estado):
    assert estado("init", "a" + "-b" * 31 + "c").returncode == 0


def test_hook_recusa_atual_com_slug_invalido(projeto):
    (projeto / ".sentinela" / "atual").write_text("../../etc\n")
    gravar_estado(projeto, "x", {"status": "em_andamento", "atual": 1})
    r = rodar("guard-escrita.py", entrada={"tool_name": "Write", "tool_input": {"file_path": str(projeto / "a.py")},
                                           "cwd": str(projeto)}, cwd=projeto)
    assert r.returncode == 2 and "slug inválido" in r.stderr


def test_status_recusa_atual_com_slug_invalido(projeto, estado):
    (projeto / ".sentinela" / "atual").write_text("../../etc\n")
    r = estado("status")
    assert r.returncode == 2 and "slug inválido" in r.stdout


def test_statusline_nao_quebra_com_atual_invalido(projeto):
    (projeto / ".sentinela" / "atual").write_text("../../etc\n")
    r = rodar("estado.py", "statusline", entrada={"cwd": str(projeto)}, cwd=projeto)
    assert r.returncode == 0 and r.stdout == ""
