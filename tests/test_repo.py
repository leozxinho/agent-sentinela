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
    regras = (REPO / "skills" / "sentinela" / "references" / "regras-comuns.md").read_text()
    readme = (REPO / "README.md").read_text()
    for s in SCRIPTS.iterdir():
        assert os.access(s, os.X_OK), f"{s.name} sem permissão de execução"
        assert f"`{s.name}" in regras, f"{s.name} não está em regras-comuns.md"
        assert f"`{s.name}" in readme, f"{s.name} não está no README"


def test_skills_com_frontmatter_valido():
    for pasta in (REPO / "skills").iterdir():
        texto = (pasta / "SKILL.md").read_text()
        assert texto.startswith("---\n"), pasta.name
        cabecalho = texto.split("---", 2)[1]
        assert re.search(rf"^name: {re.escape(pasta.name)}$", cabecalho, re.M), pasta.name
        assert re.search(r"^description: .{20,}", cabecalho, re.M), pasta.name


def test_casos_de_eval_apontam_para_scaffold_existente():
    for caso in (REPO / "evals").glob("*/case.yaml"):
        m = re.search(r"scaffold_script:\s*(\S+)", caso.read_text())
        if m:
            assert (caso.parent / m.group(1)).resolve().is_file(), caso
