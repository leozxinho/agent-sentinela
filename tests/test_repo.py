"""Consistência do repositório: versões, hooks, scripts e skills."""
import json
import os
import re

from conftest import REPO, SCRIPTS


def test_versoes_iguais():
    plugin = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text())
    market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
    versoes = {p.get("version") for p in market.get("plugins", []) if p.get("name") == "sentinela"}
    assert versoes == {plugin["version"]}


def test_hooks_apontam_para_scripts_executaveis():
    hooks = json.loads((REPO / "hooks" / "hooks.json").read_text())["hooks"]
    for grupos in hooks.values():
        for grupo in grupos:
            for h in grupo["hooks"]:
                m = re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"\s]+)", h["command"])
                assert m, h["command"]
                caminho = REPO / m.group(1)
                assert caminho.is_file(), caminho
                assert os.access(caminho, os.X_OK), f"{caminho} sem permissão de execução"


def test_scripts_executaveis_e_documentados():
    regras = (REPO / "skills" / "sentinela" / "references" / "scripts.md").read_text()
    readme = (REPO / "README.md").read_text()
    for s in SCRIPTS.iterdir():
        assert os.access(s, os.X_OK), f"{s.name} sem permissão de execução"
        assert f"`{s.name}" in regras, f"{s.name} não está em references/scripts.md"
        assert f"`{s.name}" in readme, f"{s.name} não está no README"


def test_skills_com_frontmatter_valido():
    for pasta in (REPO / "skills").iterdir():
        texto = (pasta / "SKILL.md").read_text()
        assert texto.startswith("---\n"), pasta.name
        cabecalho = texto.split("---", 2)[1]
        assert re.search(rf"^name: {re.escape(pasta.name)}$", cabecalho, re.M), pasta.name
        assert re.search(r"^description: .{20,}", cabecalho, re.M), pasta.name
        # Só o /sentinela aparece no menu "/"; as demais skills são carregadas pelo agente ou pelo modelo.
        oculta = re.search(r"^user-invocable: false$", cabecalho, re.M)
        assert (pasta.name == "sentinela") == (not oculta), f"{pasta.name}: user-invocable incorreto"



def test_versao_consistente_em_todo_o_repositorio():
    """plugin.json, marketplace.json, topo do CHANGELOG e as tags citadas nos exemplos andam juntos."""
    plugin = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text())["version"]
    market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
    versoes_market = {p["version"] for p in market["plugins"] if p.get("name") == "sentinela"}
    assert versoes_market == {plugin}, f"marketplace.json {versoes_market} != plugin.json {plugin}"
    topo = re.search(r"^## (\d+\.\d+\.\d+)", (REPO / "CHANGELOG.md").read_text(), re.M).group(1)
    assert topo == plugin, f"CHANGELOG começa em {topo}, plugin.json está em {plugin}"
    for arq in ("README.md", "examples/ci-sem-ia.yml", ".pre-commit-hooks.yaml"):
        tags = set(re.findall(r"\bv(\d+\.\d+\.\d+)\b", (REPO / arq).read_text()))
        assert tags <= {plugin}, f"{arq} cita v{', v'.join(sorted(tags - {plugin}))}; versão atual é {plugin}"


def test_pytest_na_raiz_so_coleta_tests():
    """P1.5: 'pytest' sem argumentos na raiz não coleta as fixtures de eval (evals/fixture-api/tests)."""
    import configparser
    ini = configparser.ConfigParser()
    assert ini.read(REPO / "pytest.ini"), "falta pytest.ini na raiz"
    assert ini.get("pytest", "testpaths", fallback="").split() == ["tests"]
    assert list((REPO / "evals").rglob("test_*.py")), "o caso que motivou a regra sumiu: revise este teste"
