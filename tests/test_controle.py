"""P0.1: os arquivos de controle do sentinela (estado.json, turno-usuario, ativo, atual, audit.jsonl) não aceitam
escrita do modelo pelos hooks, e a adulteração feita por fora dos hooks é detectada (HMAC e cadeia de hashes)."""
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import SCRIPTS, responder, rodar, trilha


def hook(projeto, cmd=None, **ferramenta):
    if cmd is not None:
        ferramenta = {"tool_name": "Bash", "tool_input": {"command": cmd}}
    return rodar("guard-escrita.py", entrada={**ferramenta, "cwd": str(projeto)}, cwd=projeto)


def escrever(projeto, caminho, nome="Write"):
    return hook(projeto, tool_name=nome, tool_input={"file_path": str(caminho)})


@pytest.fixture
def feature(projeto, estado):
    assert estado("init", "feat").returncode == 0
    return projeto


# ------------------------------------------------------------------ os três comandos da revisão
def test_forjar_turno_do_usuario_pelo_shell_e_bloqueado(feature):
    r = hook(feature, "echo 9999999999 > .sentinela/turno-usuario")
    assert r.returncode == 2 and "controle" in r.stderr
    assert trilha(feature)[-1]["evento"] == "controle_bloqueado"


def test_editar_estado_json_por_fora_e_detectado(feature, estado):
    p = feature / ".sentinela" / "feat" / "estado.json"
    cmd = "import json;p='.sentinela/feat/estado.json';e=json.load(open(p));e['atual']=4;json.dump(e,open(p,'w'))"
    subprocess.run([sys.executable, "-c", cmd], cwd=feature, check=True)  # fora dos hooks
    r = estado("status", "feat")
    assert r.returncode == 1 and "adulterado" in r.stdout
    assert trilha(feature)[-1]["evento"] == "estado_adulterado"
    assert json.loads(p.read_text())["atual"] == 4  # nada é regravado por cima


def test_apagar_ativo_e_bloqueado_mesmo_fora_do_pipeline(projeto):
    r = hook(projeto, "rm .sentinela/ativo")
    assert r.returncode == 2 and "controle" in r.stderr


# ------------------------------------------------------------------ outras formas de mexer nos controles
@pytest.mark.parametrize("cmd", [
    "rm -f .sentinela/ativo",
    "rm -rf .sentinela",
    "rm -rf .sentinela/feat",
    "mv .sentinela/atual /tmp/x",
    "cp /tmp/estado.json .sentinela/feat/estado.json",
    "sed -i s/4/1/ .sentinela/feat/estado.json",
    "echo '{}' >> .sentinela/audit.jsonl",
    "touch -d 2000-01-01 .sentinela/feat/estado.json",
    "truncate -s 0 .sentinela/audit.jsonl",
    "date +%s > .sentinela/ativo",
    "unlink .sentinela/turno-usuario",
    "cat ~/.sentinela/chave",
])
def test_comandos_nos_controles_sao_bloqueados(feature, cmd):
    assert hook(feature, cmd).returncode == 2, cmd


@pytest.mark.parametrize("ferramenta,alvo", [
    ("Write", ".sentinela/feat/estado.json"), ("Edit", ".sentinela/audit.jsonl"),
    ("MultiEdit", ".sentinela/atual"), ("Write", ".sentinela/turno-usuario"), ("Write", ".sentinela/ativo"),
])
def test_ferramentas_de_escrita_nos_controles_sao_bloqueadas(feature, ferramenta, alvo):
    assert escrever(feature, feature / alvo, ferramenta).returncode == 2


@pytest.mark.parametrize("cmd", [
    "cat .sentinela/audit.jsonl", "git status", "git checkout -- app", "ls .sentinela",
    "python3 $S/estado.py status", "echo x > .sentinela/feat/notas.md",
])
def test_comandos_comuns_continuam_passando_fora_do_pipeline(projeto, cmd):
    (projeto / ".sentinela" / "ativo").unlink()
    assert hook(projeto, cmd).returncode == 0, cmd


def test_artefatos_da_feature_continuam_liberados(feature):
    assert escrever(feature, feature / ".sentinela" / "feat" / "spec.md").returncode == 0


# ------------------------------------------------------------------ HMAC
def test_chave_fora_do_projeto_com_permissao_0600(feature):
    chave = Path(os.environ["HOME"]) / ".sentinela" / "chave"
    assert chave.is_file() and stat.S_IMODE(chave.stat().st_mode) == 0o600
    assert not list(feature.rglob("chave"))


def test_turno_forjado_por_fora_nao_vale_como_resposta(feature, estado):
    estado("gate", "feat", "ok")
    estado("pedir-aprovacao", "feat", "escopo")
    (feature / ".sentinela" / "turno-usuario").write_text(f"{time.time() + 60}\n")  # sem assinatura
    r = estado("aprovar", "feat", "ok")
    assert r.returncode == 1 and "não há resposta do usuário" in r.stdout
    assert any(e["evento"] == "estado_adulterado" for e in trilha(feature))
    responder(feature)  # resposta de verdade, pelo hook
    assert estado("aprovar", "feat", "ok").returncode == 0


def test_fluxo_normal_continua(feature, estado):
    estado("gate", "feat", "ok")
    estado("pedir-aprovacao", "feat", "escopo")
    responder(feature)
    assert estado("aprovar", "feat", "ok").returncode == 0
    assert estado("avancar", "feat").returncode == 0
    assert "atual" in estado("status", "feat").stdout.lower()


# ------------------------------------------------------------------ cadeia de hashes da trilha
def test_trilha_em_cadeia_e_verificar_trilha(feature, estado):
    estado("gate", "feat", "ok")
    estado("evento", "nota", "x")
    r = estado("verificar-trilha")
    assert r.returncode == 0 and "íntegra" in r.stdout
    arq = feature / ".sentinela" / "audit.jsonl"
    linhas = arq.read_text().splitlines()
    assert all("ant" in json.loads(linha) for linha in linhas)
    e = json.loads(linhas[1])
    e["evento"] = "aprovada_pelo_usuario"
    linhas[1] = json.dumps(e, ensure_ascii=False)
    arq.write_text("\n".join(linhas) + "\n")
    r = estado("verificar-trilha")
    assert r.returncode == 1 and "linha 2" in r.stdout


def test_trilha_concorrente_mantem_a_cadeia(feature):
    procs = [subprocess.Popen([sys.executable, str(SCRIPTS / "estado.py"), "evento", "paralelo", str(i)],
                              cwd=feature) for i in range(8)]
    for p in procs:
        p.wait()
    assert rodar("estado.py", "verificar-trilha", cwd=feature).returncode == 0


# ------------------------------------------------------------------ ativar e encerrar pelo script
def test_ativar_e_encerrar(projeto, estado):
    (projeto / ".sentinela" / "ativo").unlink()
    assert estado("ativar").returncode == 0
    assert (projeto / ".sentinela" / "ativo").is_file()
    assert estado("encerrar", "--sem-relatorio", "teste sem auditoria").returncode == 0
    assert not (projeto / ".sentinela" / "ativo").exists()
    eventos = [e["evento"] for e in trilha(projeto)]
    assert eventos[-2:] == ["sentinela_ativado", "encerrado_sem_relatorio"]


@pytest.mark.parametrize("cmd", [
    'git commit -m "chave em ~/.sentinela/chave (0600)"',
    "grep -rn 'sentinela/chave' README.md",
])
def test_texto_que_so_cita_a_chave_passa(feature, cmd):
    assert hook(feature, cmd).returncode == 0


@pytest.mark.parametrize("cmd", ["cat $HOME/.sentinela/chave", "cp ~/.sentinela/chave /tmp/k", "xxd ~/.sentinela/chave"])
def test_chave_como_argumento_e_bloqueada(feature, cmd):
    assert hook(feature, cmd).returncode == 2
