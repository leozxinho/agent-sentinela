"""perfil.py, --rota do check-openapi-diff.py e instalação do steering no Kiro."""
import json
import os
import shutil
import subprocess

import pytest
from conftest import REPO, rodar
from test_openapi_diff import BASE, comparar


@pytest.fixture
def perfil(tmp_path):
    arq = tmp_path / "mentor" / "profile.json"

    def _perfil(*args):
        r = rodar("perfil.py", *args, env={"SENTINELA_PERFIL": str(arq)})
        return r.returncode, (json.loads(r.stdout) if r.stdout.startswith("{") else r.stdout)
    _perfil.arquivo = arq
    return _perfil


def test_perfil_onboarding(perfil):
    assert perfil("ler") == (0, {"onboarded": False, "user_name": None, "agent_name": None,
                                 "dynamic": "junior_human_and_senior_20y_mentor"})
    rc, saida = perfil("salvar", " Leo ", "Sentinela  Jr")
    assert rc == 0 and saida["user_name"] == "Leo" and saida["agent_name"] == "Sentinela Jr"
    gravado = json.loads(perfil.arquivo.read_text())
    assert gravado["dynamic"] == "junior_human_and_senior_20y_mentor"
    assert perfil("ler")[1]["onboarded"] is True
    assert perfil("apagar")[0] == 0 and perfil("ler")[1]["onboarded"] is False


def test_perfil_aceita_arquivo_criado_a_mao(perfil):
    perfil.arquivo.parent.mkdir(parents=True)
    perfil.arquivo.write_text(json.dumps({"user_name": "Ana", "agent_name": "Mestre",
                                          "dynamic": "junior_human_and_senior_20y_mentor"}))
    assert perfil("ler")[1] | {} == {"onboarded": True, "user_name": "Ana", "agent_name": "Mestre",
                                     "dynamic": "junior_human_and_senior_20y_mentor"}


@pytest.mark.parametrize("nome", ["", "x$(id)", "a" * 41, "-opcao", "`cmd`"])
def test_perfil_recusa_nome_invalido(perfil, nome):
    assert perfil("salvar", nome, "ok")[0] == 2
    assert not perfil.arquivo.exists()


def test_perfil_ilegivel_nao_quebra(perfil):
    perfil.arquivo.parent.mkdir(parents=True)
    perfil.arquivo.write_text("{")
    rc, saida = perfil("ler")
    assert rc == 0 and saida["onboarded"] is False and "aviso" in saida


def test_rota_filtra_achados(tmp_path):
    atual = json.loads(json.dumps(BASE))
    atual["paths"].pop("/antiga")
    atual["paths"]["/cameras/{id}"]["get"]["parameters"].append(
        {"name": "tenant", "in": "query", "required": True, "schema": {"type": "string"}})
    rc, saida = comparar(tmp_path, BASE, atual, "--rota", "GET /cameras/{cameraId}")
    assert rc == 1 and {a["rota"] for a in saida["achados"]} == {"GET /cameras/{id}"}
    rc, saida = comparar(tmp_path, BASE, atual, "--rota", "/antiga", "--rota", "POST /cameras/{id}")
    assert {a["rota"] for a in saida["achados"]} == {"GET /antiga"}
    assert comparar(tmp_path, BASE, atual, "--rota", "DELETE /antiga")[0] == 0


def instalar(kiro, *args):
    """Roda o instalador com um kiro-cli falso na frente do PATH (a validação real exige login)."""
    falso = kiro.parent / "bin-falso"
    falso.mkdir(exist_ok=True)
    (falso / "kiro-cli").write_text("#!/bin/sh\nexit 0\n")
    (falso / "kiro-cli").chmod(0o755)
    env = os.environ | {"KIRO_HOME": str(kiro), "PATH": f"{falso}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run(["bash", str(REPO / "install-kiro.sh"), *args], capture_output=True, text=True,
                          env=env, timeout=60, check=False)


@pytest.mark.skipif(not shutil.which("python3"), reason="instalador exige python3")
def test_instalador_kiro_steering(tmp_path):
    kiro = tmp_path / "kiro"
    assert instalar(kiro).returncode == 0
    steering = (kiro / "steering" / "sentinela.md").read_text()
    assert "{{" not in steering and str(kiro / "skills" / "sentinela" / "scripts") in steering
    assert steering.startswith("---\ninclusion: always\n---")
    agente = json.loads((kiro / "agents" / "sentinela.json").read_text())
    assert f"file://{kiro / 'steering' / 'sentinela.md'}" in agente["resources"]
    atalho = (kiro / "skills" / "sentinela" / "SKILL.md").read_text()
    assert "papeis.py" in atalho and "lista" in atalho
    matchers = [h["matcher"] for h in agente["hooks"]["preToolUse"]]
    assert matchers.count("execute_bash") == 2 and "fs_write" in matchers

    assert instalar(kiro, "--sem-steering").returncode == 0
    assert not (kiro / "steering" / "sentinela.md").exists()
    assert not any(r.startswith("file://") for r in json.loads((kiro / "agents" / "sentinela.json").read_text())["resources"])

    instalar(kiro)
    r = instalar(kiro, "--uninstall")
    assert r.returncode == 0 and not (kiro / "steering" / "sentinela.md").exists()
    assert list((kiro / "backups").glob("*/steering/sentinela.md"))


# ------------------------------------------------------------------ Claude Code
def test_steering_sh_para_o_claude(tmp_path):
    perfil = tmp_path / "profile.json"
    perfil.write_text(json.dumps({"user_name": "Leo", "agent_name": "Mestre"}))
    r = rodar("steering.sh", env={"SENTINELA_PERFIL": str(perfil)})
    assert r.returncode == 0
    assert r.stdout.startswith("# Sentinela") and "inclusion:" not in r.stdout and "{{" not in r.stdout
    assert str(REPO / "skills" / "sentinela" / "scripts") in r.stdout
    ultima = r.stdout.strip().splitlines()[-1]
    assert ultima.startswith("Perfil atual: ") and json.loads(ultima[14:])["user_name"] == "Leo"
    estatico = rodar("steering.sh", "--sem-perfil").stdout.strip().splitlines()[-1]
    assert not estatico.startswith("Perfil atual: {")
    assert rodar("steering.sh", env={"SENTINELA_STEERING": "0"}).stdout == ""


def instalar_claude(home, *args):
    return subprocess.run(["bash", str(REPO / "install.sh"), *args], capture_output=True, text=True,
                          env=os.environ | {"CLAUDE_HOME": str(home)}, timeout=60, check=False)


def test_install_sh_importa_steering_no_claude_md(tmp_path):
    home = tmp_path / "claude"
    home.mkdir()
    (home / "CLAUDE.md").write_text("# minhas regras\n- x\n")
    assert instalar_claude(home).returncode == 0
    assert instalar_claude(home).returncode == 0          # idempotente
    claude_md = (home / "CLAUDE.md").read_text()
    assert claude_md.startswith("# minhas regras\n- x\n")
    assert claude_md.count(f"@{home}/sentinela-steering.md") == 1
    steering = (home / "sentinela-steering.md").read_text()
    assert "{{" not in steering and str(home / "skills" / "sentinela" / "scripts") in steering

    assert instalar_claude(home, "--sem-steering").returncode == 0
    assert "sentinela-steering" not in (home / "CLAUDE.md").read_text()
    assert not (home / "sentinela-steering.md").exists()

    instalar_claude(home)
    assert instalar_claude(home, "--uninstall").returncode == 0
    assert (home / "CLAUDE.md").read_text().strip() == "# minhas regras\n- x"
    assert list((home / "backups").glob("*/CLAUDE.md"))


def test_steering_sessao_fora_de_projeto_nao_injeta(tmp_path_factory, projeto):
    fora = tmp_path_factory.mktemp("fora-do-git")
    tmp_path = tmp_path_factory.mktemp("perfil")
    assert rodar("steering.sh", "--sessao", entrada={"cwd": str(fora)}).stdout == ""
    r = rodar("steering.sh", "--sessao", entrada={"cwd": str(projeto)}, env={"SENTINELA_PERFIL": str(tmp_path / "p.json")})
    assert r.stdout.startswith("# Sentinela") and "Perfil atual: {" in r.stdout
    sempre = rodar("steering.sh", "--sessao", entrada={"cwd": str(fora)}, env={"SENTINELA_STEERING": "sempre"})
    assert sempre.stdout.startswith("# Sentinela")


def test_steering_enxuto_e_roteia_todas_as_mentorias():
    texto = rodar("steering.sh", "--sem-perfil").stdout
    assert len(texto.split()) < 600, "steering entra em toda sessão: mantenha curto"
    for skill in ("verificar-impacto", "debug-socratico", "pr-review", "caderno-evolucao"):
        assert f"`{skill}`" in texto
        assert (REPO / "skills" / skill / "SKILL.md").is_file()


def test_steering_sessao_so_em_projeto_com_sentinela(tmp_path_factory, projeto):
    """P2.2: o hook SessionStart só injeta o steering em projeto com .sentinela/ (na pasta ou acima)."""
    so_git = tmp_path_factory.mktemp("so-git")
    subprocess.run(["git", "init", "-q"], cwd=so_git, check=True)
    assert rodar("steering.sh", "--sessao", entrada={"cwd": str(so_git)}).stdout == ""
    sub = projeto / "app" / "api"
    sub.mkdir(parents=True)
    assert rodar("steering.sh", "--sessao", entrada={"cwd": str(sub)}).stdout.startswith("# Sentinela")
    sempre = rodar("steering.sh", "--sessao", entrada={"cwd": str(so_git)}, env={"SENTINELA_STEERING": "sempre"})
    assert sempre.stdout.startswith("# Sentinela")
