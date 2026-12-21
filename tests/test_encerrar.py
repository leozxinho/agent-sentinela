"""P0.4: 'estado.py encerrar' só desliga o sentinela (remove .sentinela/ativo) com o relatório da auditoria válido.
Execução que falhou: 'encerrar --sem-relatorio "<motivo>"', registrado em destaque na trilha."""
import json
import subprocess
import time

from conftest import REPO, rodar, trilha


def test_auditoria_sem_relatorio_nao_encerra(projeto, estado):
    r = estado("encerrar")
    assert r.returncode == 1 and "nenhum relatório" in r.stdout
    assert (projeto / ".sentinela" / "ativo").exists()


def test_auditoria_com_relatorio_valido_encerra(projeto, estado):
    dados = json.loads(rodar("relatorio.py", "schema").stdout)
    (projeto / ".sentinela" / "auditoria.json").write_text(json.dumps(dados))
    time.sleep(0.01)
    assert rodar("relatorio.py", "montar", ".sentinela/auditoria.json", cwd=projeto).returncode == 0
    r = estado("encerrar")
    assert r.returncode == 0, r.stdout
    assert not (projeto / ".sentinela" / "ativo").exists()
    assert trilha(projeto)[-1]["evento"] == "sentinela_encerrado"


def test_relatorio_invalido_nao_encerra(projeto, estado):
    aud = projeto / ".sentinela" / "auditorias"
    aud.mkdir()
    (aud / "2026-12-21-0900.md").write_text("# relatório à mão\n")
    r = estado("encerrar")
    assert r.returncode == 1 and "relatorio.py" in r.stdout
    assert (projeto / ".sentinela" / "ativo").exists()


def test_sem_relatorio_exige_motivo_e_fica_na_trilha(projeto, estado):
    assert estado("encerrar", "--sem-relatorio").returncode == 2
    r = estado("encerrar", "--sem-relatorio", "subagente falhou")
    assert r.returncode == 0 and not (projeto / ".sentinela" / "ativo").exists()
    ev = trilha(projeto)[-1]
    assert ev["evento"] == "encerrado_sem_relatorio" and ev["detalhe"] == "subagente falhou"


def test_execucao_do_dev_encerra_sem_relatorio_de_auditoria(projeto, estado):
    estado("init", "f")
    estado("bloquear", "f", "parou")
    r = estado("encerrar")
    assert r.returncode == 0, r.stdout
    assert not (projeto / ".sentinela" / "ativo").exists()


def test_ja_inativo(projeto, estado):
    (projeto / ".sentinela" / "ativo").unlink()
    r = estado("encerrar")
    assert r.returncode == 0 and "inativo" in r.stdout


def test_hook_fim_manda_rodar_encerrar(projeto):
    fim = {"cwd": str(projeto), "agent_type": "sentinela:sentinela", "stop_hook_active": False}
    r = rodar("guardiao.py", "hook-fim", entrada=fim, cwd=projeto)
    assert r.returncode == 2 and "estado.py encerrar" in r.stderr and "rm -f" not in r.stderr


def test_nenhuma_instrucao_manda_apagar_o_ativo():
    r = subprocess.run(["git", "grep", "-n", "rm -f .sentinela/ativo", "--", ".", ":!tests", ":!CHANGELOG.md"],
                       cwd=REPO, capture_output=True, text=True, check=False)
    assert r.stdout == "", r.stdout
