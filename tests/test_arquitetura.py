"""Regras de arquitetura (codekb.py regras), ADR verificado, gates de ameacas.md e migracao.md e validação
sem custo do fixture."""
import importlib.util
import json
import re
import subprocess
import sys

import pytest
from conftest import REPO, SCRIPTS, rodar


def repo_git(base, arquivos):
    for nome, texto in arquivos.items():
        p = base / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto)
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
        subprocess.run(["git", *cmd], cwd=base, check=True, capture_output=True)


CAMADAS = {
    "app/api/rotas.py": "from app.application import casos\n",
    "app/application/casos.py": "from app.domain import camera\n",
    "app/domain/camera.py": "class Camera: ...\n",
}


def regras(tmp_path, texto):
    (tmp_path / ".sentinela").mkdir(exist_ok=True)
    (tmp_path / ".sentinela" / "arquitetura.yml").write_text(texto)
    return rodar("codekb.py", "regras", cwd=tmp_path)


# ------------------------------------------------------------ codekb regras
def test_regras_sem_arquivo_confere_so_ciclos(tmp_path):
    repo_git(tmp_path, CAMADAS)
    r = rodar("codekb.py", "regras", cwd=tmp_path)
    assert r.returncode == 0 and "só ciclos" in r.stdout


CICLO = dict(CAMADAS, **{"app/domain/camera.py": "from app.application import casos\nclass Camera: ...\n"})


def test_ciclo_reprova_com_ou_sem_regras(tmp_path):
    repo_git(tmp_path, CICLO)
    r = rodar("codekb.py", "regras", cwd=tmp_path)
    assert r.returncode == 1 and "CICLO: app/application <-> app/domain" in r.stdout
    assert "app/domain -> app/application em app/domain/camera.py" in r.stdout
    r = regras(tmp_path, "regras:\n  - modulo: app/api\n    nao_pode_depender_de: [app/infra]\n")
    assert r.returncode == 1 and "ciclos: 1" in r.stdout


def test_metricas_orfaos_sem_teste_e_historico(tmp_path):
    arquivos = dict(CAMADAS, **{"app/legado/velho.py": "x = 1\n", "app/api/main.py": "from app.api import rotas\n",
                                "tests/test_dom.py": "from app.domain.camera import Camera\n"})
    repo_git(tmp_path, arquivos)
    assert rodar("codekb.py", "gerar", cwd=tmp_path).returncode == 0
    inv = (tmp_path / ".sentinela" / "codekb" / "inventario.md").read_text()
    assert "Acoplamento e sinais" in inv and "| app/domain | 1 | 0 | 0.00 |" in inv
    r = rodar("codekb.py", "metricas", cwd=tmp_path)
    assert r.returncode == 0
    assert "Órfãos" in r.stdout and "app/legado" in r.stdout.split("Órfãos")[1].splitlines()[0]
    assert "app/api" not in r.stdout.split("Órfãos")[1].splitlines()[0]  # tem ponto de entrada
    sem = r.stdout.split("Sem teste")[1].splitlines()[0]
    assert "app/application" in sem and "app/domain" not in sem
    assert "Comparado com a base" in r.stdout
    (tmp_path / "app/domain/camera.py").write_text("from app.application import casos\n")
    r = rodar("codekb.py", "metricas", cwd=tmp_path)
    assert "CICLO" in r.stdout and "ciclos 0 -> 1" in r.stdout
    assert len((tmp_path / ".sentinela" / "codekb" / "historico.jsonl").read_text().splitlines()) == 1


def test_metricas_script_chamado_pelo_caminho_nao_e_orfao_nem_sem_teste(tmp_path):
    """Falso positivo achado no próprio repositório: scripts rodados por subprocess/importlib nos testes e
    citados pelo caminho na configuração não são órfãos nem sem teste."""
    repo_git(tmp_path, {
        "ferramentas/scripts/limpar.py": "print('ok')\n",
        "ferramentas/scripts/__init__.py": "",
        "servico/api.py": "x = 1\n",
        "servico/outro.py": "from servico import api\n",
        "hooks/hooks.json": '{"cmd": "python3 ${ROOT}/ferramentas/scripts/limpar.py"}\n',
        "tests/test_limpar.py": "import subprocess\nsubprocess.run(['python3', SCRIPTS / 'limpar.py'])\n",
    })
    r = rodar("codekb.py", "metricas", cwd=tmp_path)
    orfaos = r.stdout.split("Órfãos")[1].splitlines()[0] if "Órfãos" in r.stdout else ""
    sem = r.stdout.split("Sem teste")[1].splitlines()[0] if "Sem teste" in r.stdout else ""
    assert "ferramentas" not in orfaos and "ferramentas" not in sem, r.stdout
    assert "servico" in sem  # nenhum teste cita o serviço: continua acusado
    (tmp_path / "hooks/hooks.json").write_text("{}\n")
    r = rodar("codekb.py", "metricas", cwd=tmp_path)
    assert "ferramentas" in r.stdout.split("Órfãos")[1].splitlines()[0]  # citado só por teste: órfão


def test_propor_regras(tmp_path):
    arquivos = dict(CAMADAS, **{"app/domain/camera.py": "from app.api import rotas\nclass Camera: ...\n",
                                "app/application/casos.py": "from app.domain import camera\nfrom app.infra import db\n",
                                "app/infra/db.py": "x = 1\n"})
    repo_git(tmp_path, arquivos)
    r = rodar("codekb.py", "propor-regras", cwd=tmp_path)
    out = r.stdout
    assert r.returncode == 0
    assert "# SUSPEITA: app/application -> app/infra" in out and "aplicação deveria depender só do núcleo" in out
    assert "# SUSPEITA: app/domain -> app/api" in out
    assert not (tmp_path / ".sentinela" / "arquitetura.yml").exists()
    assert rodar("codekb.py", "propor-regras", "--gravar", cwd=tmp_path).returncode == 0
    r = rodar("codekb.py", "regras", cwd=tmp_path)  # o rascunho reprova justamente as suspeitas
    assert r.returncode == 1 and "app/application -> app/infra" in r.stdout
    assert rodar("codekb.py", "propor-regras", "--gravar", cwd=tmp_path).returncode == 1


def test_regras_aprova_camadas_corretas(tmp_path):
    repo_git(tmp_path, CAMADAS)
    r = regras(tmp_path, "regras:\n  - modulo: app/domain\n    pode_depender_de: []\n"
                         "  - modulo: app/application\n    pode_depender_de: [app/domain]\n")
    assert r.returncode == 0 and "APROVADO" in r.stdout


def test_regras_reprova_dependencia_proibida_com_evidencia(tmp_path):
    arquivos = dict(CAMADAS, **{"app/domain/camera.py": "from app.api import rotas\nclass Camera: ...\n"})
    repo_git(tmp_path, arquivos)
    r = regras(tmp_path, "regras:\n  - modulo: app/domain\n    pode_depender_de: []\n    motivo: ADR-0002\n"
                         "  - modulo: 'app/a*'\n    nao_pode_depender_de: [app/api]\n")
    assert r.returncode == 1
    assert "VIOLAÇÃO: app/domain -> app/api em app/domain/camera.py; regra 1 (ADR-0002)" in r.stdout


def test_regras_avisa_modulo_inexistente_e_recusa_regra_incompleta(tmp_path):
    repo_git(tmp_path, CAMADAS)
    r = regras(tmp_path, "regras:\n  - modulo: app/nada\n    pode_depender_de: []\n")
    assert r.returncode == 0 and "AVISO" in r.stdout and "app/nada" in r.stdout
    assert regras(tmp_path, "regras:\n  - modulo: app/domain\n").returncode == 2
    assert regras(tmp_path, "regras: [\n").returncode == 2


def test_leitor_sem_pyyaml(monkeypatch):
    spec = importlib.util.spec_from_file_location("codekb", SCRIPTS / "codekb.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setitem(sys.modules, "yaml", None)  # import yaml -> ImportError
    lido = mod.ler_regras("regras:\n  # comentário\n  - modulo: app/domain\n    pode_depender_de: []  # fechado\n"
                          "    motivo: \"ADR-0002\"\n  - modulo: app/api\n    nao_pode_depender_de: [app/infra, 'x/*']\n")
    assert lido == [{"modulo": "app/domain", "pode_depender_de": [], "motivo": "ADR-0002"},
                    {"modulo": "app/api", "nao_pode_depender_de": ["app/infra", "x/*"]}]
    assert mod.ler_regras("isto não é yaml") is None


# ------------------------------------------------------------ adr verificar
def test_adr_verificar(tmp_path):
    rodar("adr.py", "novo", "Domínio sem framework", "--status", "aceito", cwd=tmp_path)
    r = rodar("adr.py", "verificar", cwd=tmp_path)
    assert r.returncode == 1 and "ADR-0001" in r.stdout and "vazio" in r.stdout
    regras(tmp_path, "regras:\n  - modulo: app/domain\n    pode_depender_de: []\n    motivo: ADR-0001\n")
    assert rodar("adr.py", "verificar", cwd=tmp_path).returncode == 0
    rodar("adr.py", "novo", "Paginação por cursor", "--status", "aceito", cwd=tmp_path)
    adr2 = next((tmp_path / "docs" / "adr").glob("0002-*.md"))
    adr2.write_text(adr2.read_text().replace("## Como verificar\n", "## Como verificar\n`tests/test_pag.py`\n"))
    r = rodar("adr.py", "verificar", cwd=tmp_path)
    assert r.returncode == 1 and "não existem: tests/test_pag.py" in r.stdout
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_pag.py").write_text("")
    assert rodar("adr.py", "verificar", cwd=tmp_path).returncode == 0
    rodar("adr.py", "novo", "Proposto sem verificação", cwd=tmp_path)  # proposto não conta
    assert rodar("adr.py", "verificar", cwd=tmp_path).returncode == 0


# ------------------------------------------------------------ check-ameacas
AMEACAS = """# Modelo de ameaças: câmeras
## Escopo e implantação
API multi-tenant.
## Diagrama de fluxo de dados
```mermaid
graph LR
  subgraph Internet
    U[Usuário]
  end
  U --> API
```
## Ameaças
| # | Elemento | STRIDE | Ameaça | Risco | Mitigação (onde) | Requisito/CA |
|---|---|---|---|---|---|---|
| 1 | API | E | outro tenant lê câmera | alto | filtro por tenant no caso de uso | R3, CA5 |
| 2 | API | D | listagem sem limite | médio | limite 100 | R2 |
| 3 | Log | I | token no log | alto | | |
## Risco residual e aceites
- Ameaça 3 aceita pelo usuário: logs ficam só no host local.
"""
SPEC = "## Requisitos\n- R2: limita\n- R3: isola tenant\n## Critérios de aceite\n- CA5 (R3): outro tenant recebe 404\n"


def ameacas(tmp_path, texto, spec=SPEC):
    pasta = tmp_path / ".sentinela" / "f"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "ameacas.md").write_text(texto)
    if spec is not None:
        (pasta / "spec.md").write_text(spec)
    return rodar("check-ameacas.py", ".sentinela/f", cwd=tmp_path)


def test_ameacas_aprovado(tmp_path):
    r = ameacas(tmp_path, AMEACAS)
    assert r.returncode == 0, r.stdout
    assert "risco alto: 2" in r.stdout


def test_ameacas_reprova(tmp_path):
    texto = (AMEACAS.replace("R3, CA5", "R9").replace("- Ameaça 3 aceita pelo usuário: logs ficam só no host local.", "")
             .replace("| D |", "| X |").replace("subgraph Internet", "").replace("  end\n", ""))
    texto = texto.replace("| 3 | Log", "| 4 | Fila | T | adulteração | alto | assinatura | |\n| 3 | Log")
    r = ameacas(tmp_path, texto)
    out = r.stdout
    assert r.returncode == 1
    for trecho in ("fronteira de confiança", "ameaça 1: cita R9", "ameaça 2: STRIDE 'X'",
                   "ameaça 3 (risco alto) sem mitigação", "ameaça 4 (risco alto): mitigação não virou requisito"):
        assert trecho in out, (trecho, out)


def test_ameacas_nao_aplicavel_e_ausente(tmp_path):
    assert ameacas(tmp_path, "Modelo de ameaças não aplicável: script local sem rede e sem dados de terceiros.",
                   spec=None).returncode == 0
    assert ameacas(tmp_path, "Modelo de ameaças não aplicável: x", spec=None).returncode == 1
    assert rodar("check-ameacas.py", ".sentinela/outra", cwd=tmp_path).returncode == 2


# ------------------------------------------------------------ check-migracao
MIGRACAO = """# Migração: separar nome em nome e sobrenome
## O que muda e quem usa
Coluna `nome` em `clientes`; lida pela API e pelo relatório; escrita só pela API.
## Janela de compatibilidade
Duas versões convivem por uma semana.
## Sequência
1. Expandir: criar colunas novas, código escreve nas duas.
2. Migrar: job idempotente copia os dados.
3. Verificar: contagem e amostra batem.
4. Contrair: remover `nome` (ver Contração).
## Volta (rollback)
Até o estágio 3, voltar a versão anterior; as colunas novas são ignoradas.
## Falha no meio
Job retoma pelo último id processado.
## Contração
Passo separado, só com pedido explícito do usuário, em outra execução.
## Verificação
Testes com fakes para leitura nos dois formatos; aplicação no banco: não validado (exige banco).
"""


def migracao(tmp_path, texto):
    pasta = tmp_path / ".sentinela" / "m"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "migracao.md").write_text(texto)
    return rodar("check-migracao.py", ".sentinela/m", cwd=tmp_path)


def test_migracao_aprovada(tmp_path):
    r = migracao(tmp_path, MIGRACAO)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("troca, esperado", [
    (("## Janela de compatibilidade\nDuas versões convivem por uma semana.\n", ""), "'Janela de compatibilidade' ausente"),
    (("Até o estágio 3, voltar a versão anterior; as colunas novas são ignoradas.", "Não há."), "sem caminho de volta"),
    (("Passo separado, só com pedido explícito do usuário, em outra execução.", "Remove a coluna no fim."),
     "Contração precisa ser passo separado"),
    (("3. Verificar: contagem e amostra batem.\n", ""), "sem os estágios: verificar"),
    (("1. Expandir", "1. Migrar antes; expandir"), "fora da ordem"),
    (("Job retoma", "O sentinela aplica a migração e o job retoma"), "não aplica migração"),
])
def test_migracao_reprova(tmp_path, troca, esperado):
    r = migracao(tmp_path, MIGRACAO.replace(*troca))
    assert r.returncode == 1 and esperado in r.stdout, r.stdout


def test_migracao_irreversivel_aceita(tmp_path):
    texto = MIGRACAO.replace("Até o estágio 3, voltar a versão anterior; as colunas novas são ignoradas.",
                             "Não há volta: irreversível, aceito pelo usuário em 2026-12-18.")
    assert migracao(tmp_path, texto).returncode == 0


# ------------------------------------------------------------ validação sem custo
def test_validar_fixture_detecta_tudo_que_e_de_script():
    r = subprocess.run([sys.executable, str(REPO / "evals" / "validar.py")], capture_output=True, text=True,
                       timeout=180, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FALTOU" not in r.stdout and "APROVADO" in r.stdout


# ------------------------------------------------------------ check-deps
def test_deps_python(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "meu-app"\ndependencies = ["fastapi", "PyYAML>=6",'
                                             ' "requests", "uvicorn"]\n[project.optional-dependencies]\n'
                                             'dev = ["pytest", "httpx"]\n[tool.ruff]\nline-length = 100\n')
    (tmp_path / "requirements-extra.txt").write_text("redis==5.0  # cache\n-r base.txt\n")
    (tmp_path / "meu_app").mkdir()
    (tmp_path / "meu_app" / "util.py").write_text("x = 1\n")
    (tmp_path / "meu_app" / "main.py").write_text(
        "import os, json\nimport yaml\nfrom fastapi import FastAPI\nfrom meu_app import util\nfrom . import util\n"
        "import boto3\ntry:\n    import ujson\nexcept ImportError:\n    ujson = None\n")
    (tmp_path / "Makefile").write_text("cache:\n\tpip install redis\n")
    r = rodar("check-deps.py", cwd=tmp_path)
    assert r.returncode == 1
    assert "meu_app/main.py:6: importa 'boto3'" in r.stdout
    assert "ujson" not in r.stdout and "'yaml'" not in r.stdout and "'os'" not in r.stdout
    assert "'requests' declarado e não usado" in r.stdout and "'httpx' declarado e não usado" in r.stdout
    for usado in ("'redis'", "'uvicorn'", "'pytest'", "'fastapi'", "'pyyaml'", "meu-app"):
        assert usado not in r.stdout, usado


def test_deps_js(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({
        "scripts": {"start": "pm2 start index.js"},
        "dependencies": {"express": "4", "lodash": "4", "@aws-sdk/client-s3": "3", "pm2": "5"},
        "devDependencies": {"eslint": "9", "@types/express": "4", "left-pad": "1"}}))
    (tmp_path / "index.js").write_text("const express = require('express')\nimport fs from 'node:fs'\n"
                                        "import path from 'path'\nimport { S3 } from '@aws-sdk/client-s3/dist'\n"
                                        "import dayjs from 'dayjs'\nimport x from './local'\n")
    r = rodar("check-deps.py", cwd=tmp_path)
    assert r.returncode == 1 and "index.js:5: importa 'dayjs'" in r.stdout
    assert "'lodash' declarado e não usado" in r.stdout and "'left-pad' declarado" in r.stdout
    for ok in ("'express'", "'pm2'", "'eslint'", "@types/express", "client-s3", "'path'", "'fs'"):
        assert ok not in r.stdout, ok


def test_deps_import_tardio_protegido_e_implicito(tmp_path):
    """Falsos positivos achados no próprio repositório: import tardio numa função de um pacote que o arquivo
    confere com try/except ImportError em outro ponto (check-workflows.py) e httpx exigido pelo TestClient."""
    (tmp_path / "requirements.txt").write_text("fastapi\nhttpx\nhttps://exemplo.com/pacote.whl\n")
    (tmp_path / "ferramenta.py").write_text(
        "def carregar(c):\n    import yaml\n    return yaml.safe_load(c)\n\n\ndef main():\n    try:\n"
        "        import yaml  # noqa: F401\n    except ImportError:\n        return 2\n"
        "    import boto3\n    return carregar('x')\n")
    (tmp_path / "test_api.py").write_text("from fastapi.testclient import TestClient\n")
    r = rodar("check-deps.py", cwd=tmp_path)
    assert "Declaradas: 2 " in r.stdout, r.stdout  # httpx é lido; a URL não vira pacote
    assert "'yaml'" not in r.stdout and "'httpx'" not in r.stdout, r.stdout
    assert "ferramenta.py:11: importa 'boto3'" in r.stdout  # o try do yaml não protege outros pacotes
    (tmp_path / "test_api.py").write_text("import fastapi\n")
    assert "'httpx' declarado e não usado" in rodar("check-deps.py", cwd=tmp_path).stdout


def test_deps_monorepo_cada_pacote_no_seu_manifesto(tmp_path):
    """O manifesto de um pacote irmão não satisfaz o import de outro; a raiz do workspace vale para todos."""
    arqs = {
        "pyproject.toml": '[project]\nname = "raiz"\n[project.optional-dependencies]\ndev = ["pytest"]\n',
        "servicos/a/requirements.txt": "requests\n",
        "servicos/a/app.py": "import requests\nimport redis\n",
        "servicos/a/test_app.py": "import pytest\n",
        "servicos/b/requirements/base.txt": "redis\nboto3\n",
        "servicos/b/worker.py": "import redis\n",
        "web/package.json": json.dumps({"dependencies": {"react": "18"}}),
        "web/src/App.jsx": "import React from 'react'\nimport axios from 'axios'\n",
        "admin/package.json": json.dumps({"dependencies": {"axios": "1"}}),
        "admin/main.js": "import axios from 'axios'\n",
        "scripts/solto.py": "import numpy\n",
    }
    for rel, conteudo in arqs.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(conteudo)
    r = rodar("check-deps.py", cwd=tmp_path)
    assert r.returncode == 1, r.stdout
    assert "servicos/a/app.py:2: importa 'redis', que não está declarado em servicos/a/requirements.txt" in r.stdout
    assert "web/src/App.jsx:2: importa 'axios', que não está em web/package.json" in r.stdout
    assert "worker.py" not in r.stdout and "admin/main.js" not in r.stdout and "'pytest'" not in r.stdout
    assert "servicos/b/requirements/base.txt: 'boto3' declarado e não usado" in r.stdout
    assert "scripts/solto.py:1: importa 'numpy', que não está declarado em pyproject.toml" in r.stdout  # a raiz vale
    (tmp_path / "pyproject.toml").unlink()
    (tmp_path / "servicos/a/test_app.py").unlink()
    r = rodar("check-deps.py", cwd=tmp_path)
    assert "numpy" not in r.stdout and "Não conferidos" in r.stdout and "scripts/solto.py" in r.stdout, r.stdout


def test_deps_sem_manifesto(tmp_path):
    assert rodar("check-deps.py", cwd=tmp_path).returncode == 2


# ------------------------------------------------------------ release.sh
def copia_para_release(tmp_path):
    for rel in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "CHANGELOG.md", "README.md",
                "examples/ci-sem-ia.yml", ".pre-commit-hooks.yaml", "release.sh"):
        destino = tmp_path / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text((REPO / rel).read_text())
    (tmp_path / "release.sh").chmod(0o755)
    # O CHANGELOG real pode já ter "## Não lançado"; o teste parte de um CHANGELOG sem essa seção.
    ch = tmp_path / "CHANGELOG.md"
    ch.write_text(re.sub(r"^## Não lançado\n.*?(?=^## \d)", "", ch.read_text(), count=1, flags=re.M | re.S))
    return json.loads((REPO / ".claude-plugin" / "plugin.json").read_text())["version"]


def test_release(tmp_path):
    atual = copia_para_release(tmp_path)
    maj, mi, pa = (int(x) for x in atual.split("."))
    nova = f"{maj}.{mi + 1}.0"

    def rel(*a):
        return subprocess.run(["bash", str(tmp_path / "release.sh"), *a], capture_output=True, text=True,
                              timeout=60, check=False)

    assert rel("x").returncode == 2
    assert rel(atual).returncode == 1
    r = rel(nova)
    assert r.returncode == 1 and "Não lançado" in r.stderr
    ch = tmp_path / "CHANGELOG.md"
    ch.write_text(ch.read_text().replace("# Changelog\n", "# Changelog\n\n## Não lançado\n\n", 1))
    assert "vazia" in rel(nova).stderr
    ch.write_text(ch.read_text().replace("## Não lançado\n\n", "## Não lançado\n\n- algo novo\n", 1))
    r = rel(nova)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"git tag -a v{nova}" in r.stdout
    assert json.loads((tmp_path / ".claude-plugin/plugin.json").read_text())["version"] == nova
    assert f"## {nova}\n\n- algo novo" in ch.read_text()
    for arq in ("README.md", "examples/ci-sem-ia.yml", ".pre-commit-hooks.yaml"):
        texto = (tmp_path / arq).read_text()
        assert f"v{atual}" not in texto and f"v{nova}" in texto, arq
