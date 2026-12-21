"""check-design-tokens.py, check-i18n.py, check-workflows.py e check-secrets.py."""
import json

import pytest
from conftest import rodar


def escrever(base, arquivos):
    for nome, conteudo in arquivos.items():
        p = base / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(conteudo)


# ---------- design tokens
def test_tokens_acha_cor_medida_e_tailwind(tmp_path):
    escrever(tmp_path, {
        "src/Botao.tsx": 'const s = { color: "#3a7bd5", padding: "13px" };\n<div className="bg-[#123456] p-4" />\n',
        "src/ok.css": ".a { color: var(--cor); margin: 0; border-width: 1px; }\n",
        "src/theme.ts": 'export const azul = "#3a7bd5";\n',
        "src/x.test.tsx": 'expect(cor).toBe("#ffffff")\n',
        "src/ignorado.css": ".b { color: #fff; } /* sentinela: ignore-token */\n",
    })
    r = rodar("check-design-tokens.py", "src", "--json", cwd=tmp_path)
    d = json.loads(r.stdout)
    assert r.returncode == 1
    assert sorted(a["tipo"] for a in d["achados"]) == ["cor", "medida", "tailwind-arbitrario"]
    assert all(a["arquivo"].endswith("Botao.tsx") for a in d["achados"])
    assert rodar("check-design-tokens.py", "src", "--max", "3", cwd=tmp_path).returncode == 0
    assert rodar("check-design-tokens.py", "nao-existe", cwd=tmp_path).returncode == 2


# ---------- i18n
def test_i18n_chaves_faltando_e_uso_no_codigo(tmp_path):
    escrever(tmp_path, {
        "locales/pt-BR.json": json.dumps({"home": {"titulo": "Início", "vazio": "Nada aqui"}}),
        "locales/en.json": json.dumps({"home": {"titulo": "Home"}, "extra": "x"}),
        "src/App.tsx": 't("home.titulo"); t("home.sumiu"); <Trans i18nKey="home.vazio" />',
    })
    r = rodar("check-i18n.py", "locales", "--codigo", "src", "--json", cwd=tmp_path)
    d = json.loads(r.stdout)
    assert r.returncode == 1 and d["base"] == "pt-BR"
    assert any("en: falta a chave 'home.vazio'" in f for f in d["falhas"])
    assert any("'home.sumiu'" in f for f in d["falhas"])
    assert any("'extra' não existe" in a for a in d["avisos"])


def test_i18n_pastas_por_idioma_com_namespace(tmp_path):
    escrever(tmp_path, {
        "locales/pt/common.json": json.dumps({"ok": "Certo"}),
        "locales/en/common.json": json.dumps({"ok": "Right"}),
        "src/a.ts": 't("common:ok"); t("ok")',
    })
    assert rodar("check-i18n.py", "locales", "--codigo", "src", cwd=tmp_path).returncode == 0


def test_i18n_erros_de_uso(tmp_path):
    (tmp_path / "vazio").mkdir()
    assert rodar("check-i18n.py", "vazio", cwd=tmp_path).returncode == 2
    assert rodar("check-i18n.py", cwd=tmp_path).returncode == 2


# ---------- workflows (PyYAML; sem ele os testes de workflow são pulados)
sem_yaml = pytest.mark.skipif(__import__("importlib").util.find_spec("yaml") is None, reason="PyYAML ausente")

WF_RUIM = """
name: ruim
on: pull_request_target
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - uses: terceiro/acao@main
      - run: echo "${{ github.event.pull_request.title }}"
"""
WF_BOM = """
name: bom
on: [push]
permissions:
  contents: read
jobs:
  t:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: terceiro/acao@0123456789abcdef0123456789abcdef01234567
      - run: echo "$TITULO"
        env:
          TITULO: ${{ github.event.pull_request.title }}
"""


@sem_yaml
def test_workflows_reprova_padroes_perigosos(tmp_path):
    escrever(tmp_path, {".github/workflows/ruim.yml": WF_RUIM})
    r = rodar("check-workflows.py", "--json", cwd=tmp_path)
    d = json.loads(r.stdout)
    assert r.returncode == 1
    texto = " ".join(d["falhas"])
    assert "checkout do código do PR" in texto and "injeção de script" in texto and "branch móvel" in texto
    assert any("sem `permissions`" in a for a in d["avisos"])


@sem_yaml
def test_workflows_aprova_workflow_seguro(tmp_path):
    escrever(tmp_path, {".github/workflows/bom.yml": WF_BOM})
    r = rodar("check-workflows.py", cwd=tmp_path)
    assert r.returncode == 0, r.stdout


@sem_yaml
def test_workflows_yaml_invalido_e_pasta_ausente(tmp_path):
    escrever(tmp_path, {"wf/x.yml": "on: [push\n"})
    assert rodar("check-workflows.py", "wf", cwd=tmp_path).returncode == 2
    assert rodar("check-workflows.py", "nao-existe", cwd=tmp_path).returncode == 2


# ---------- segredos
AWS = "AKIA" + "IOSFODNN7EXAMPLQ"


def test_secrets_acha_e_mascara(tmp_path):
    escrever(tmp_path, {
        "app/config.py": f'KEY = "{AWS}"\nDB = "postgres://user:s3nh4forte@host/db"\npassword = "umaSenhaLonga123"\n',
        "app/ok.py": 'password = "changeme"\nTOKEN = os.environ["TOKEN"]\n',
        "app/doc.md": f"exemplo {AWS} sentinela: ignore-secret\n",
        ".env": "X=1\n", ".env.example": "X=\n",
    })
    r = rodar("check-secrets.py", ".", "--json", cwd=tmp_path)
    itens = json.loads(r.stdout)
    assert r.returncode == 1
    tipos = {(i["nivel"], i["tipo"]) for i in itens}
    assert ("FALHA", "AWS access key") in tipos and ("FALHA", "URL com senha") in tipos
    assert ("FALHA", "arquivo .env versionado") in tipos
    assert ("AVISO", "atribuição de password") in tipos
    assert not any(i["arquivo"].endswith(("ok.py", "doc.md", ".env.example")) for i in itens)
    assert AWS not in r.stdout and "s3nh4forte" not in r.stdout


def test_secrets_usa_git_ls_files(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    escrever(tmp_path, {"rastreado.py": "x = 1\n", "solto.py": f'K = "{AWS}"\n'})
    subprocess.run(["git", "add", "rastreado.py"], cwd=tmp_path, check=True)
    assert rodar("check-secrets.py", cwd=tmp_path).returncode == 0


@sem_yaml
def test_workflows_action_oficial_por_tag_vira_aviso_low(tmp_path):
    """P2.7: actions/ e github/ fixadas por tag não reprovam, mas aparecem como aviso LOW."""
    escrever(tmp_path, {".github/workflows/x.yml": "on: push\npermissions: {contents: read}\njobs:\n  a:\n"
                        "    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
                        "      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065  # v5.6.0\n"})
    r = rodar("check-workflows.py", "--json", cwd=tmp_path)
    d = json.loads(r.stdout)
    assert r.returncode == 0
    assert [a for a in d["avisos"] if "actions/checkout@v4" in a and "LOW" in a]
    assert not [a for a in d["avisos"] if "setup-python" in a]
