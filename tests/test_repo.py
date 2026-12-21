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
        texto = re.sub(r"@[0-9a-f]{40}\s+#\s*v\S+", "", (REPO / arq).read_text())  # versão de action fixada por SHA
        tags = set(re.findall(r"\bv(\d+\.\d+\.\d+)\b", texto))
        assert tags <= {plugin}, f"{arq} cita v{', v'.join(sorted(tags - {plugin}))}; versão atual é {plugin}"


def test_pytest_na_raiz_so_coleta_tests():
    """P1.5: 'pytest' sem argumentos na raiz não coleta as fixtures de eval (evals/fixture-api/tests)."""
    import configparser
    ini = configparser.ConfigParser()
    assert ini.read(REPO / "pytest.ini"), "falta pytest.ini na raiz"
    assert ini.get("pytest", "testpaths", fallback="").split() == ["tests"]
    assert list((REPO / "evals").rglob("test_*.py")), "o caso que motivou a regra sumiu: revise este teste"


def test_readme_nao_promete_trava_absoluta():
    """P1.6: os hooks leem o texto do comando; o README não pode prometer o que eles não garantem."""
    readme = (REPO / "README.md").read_text()
    for exagero in ("não consegue ignorar", "não pode ser escrito antes da hora"):
        assert exagero not in readme, exagero
    assert "## Limites das travas" in readme
    limites = readme.split("## Limites das travas", 1)[1].split("\n## ", 1)[0]
    for termo in ("texto do comando", "python3", "chave", "--manual", "--nao-verificada"):
        assert termo in limites, termo


def test_licenca_apache_e_metadados_do_plugin():
    """P2.1: LICENSE com o texto da Apache-2.0 e plugin.json com license, homepage e repository."""
    licenca = (REPO / "LICENSE").read_text()
    assert "Apache License" in licenca and "Version 2.0, January 2004" in licenca
    assert "END OF TERMS AND CONDITIONS" in licenca
    plugin = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text())
    assert plugin["license"] == "Apache-2.0"
    assert plugin["homepage"] == plugin["repository"] == "https://github.com/leozxinho/agent-sentinela"
    assert "Apache-2.0" in (REPO / "README.md").read_text()


def test_descricoes_das_skills_curtas():
    """P2.3: a descrição de toda skill entra no contexto de toda sessão; até ~200 caracteres cada."""
    total = 0
    for pasta in (REPO / "skills").iterdir():
        cab = (pasta / "SKILL.md").read_text().split("---", 2)[1]
        desc = re.search(r"^description: (.*)$", cab, re.M).group(1)
        assert len(desc) <= 220, f"{pasta.name}: {len(desc)} caracteres"
        assert ": " not in desc, f"{pasta.name}: ': ' quebra o YAML"
        total += len(desc)
    assert total <= 6800, total


def test_contexto_fixo_enxuto_e_modos_em_referencias():
    """P2.4: o que entra em toda execução (agente + regras-comuns) fica enxuto; instrução de um modo só
    (--fix, aceites, formato do histórico, gravar memória) vive em referência lida sob demanda."""
    refs = REPO / "skills" / "sentinela" / "references"
    agente = (REPO / "agents" / "sentinela.md").read_text()
    regras = (refs / "regras-comuns.md").read_text()
    assert len(agente) <= 12200, len(agente)
    assert len(regras) <= 4200, len(regras)
    for nome in ("fix.md", "aceites.md", "historico.md", "memoria.md"):
        assert (refs / nome).is_file(), nome
    assert "references/fix.md" in agente and "Exija git limpo" not in agente
    assert "aceites.md" in regras and "aceito_por" not in regras
    assert "nota_geral" not in regras and "memoria.md" in regras
    assert "aceites.md" in (REPO / "skills/sentinela/scripts/aceitos.py").read_text()
    assert "regras-comuns.md`)" not in (REPO / "README.md").read_text().split("ignore.yml` com", 1)[1][:200]


def test_workflows_do_repo_fixam_actions_por_sha():
    """P2.7: toda action da CI do sentinela e do exemplo de CI vem fixada por SHA, com a versão no comentário."""
    arquivos = list((REPO / ".github" / "workflows").glob("*.yml")) + [REPO / "examples" / "ci-sem-ia.yml"]
    usos = [(a.name, linha.strip()) for a in arquivos for linha in a.read_text().splitlines()
            if re.match(r"\s*(-\s+)?uses:", linha)]
    assert usos
    for arq, linha in usos:
        assert re.search(r"@[0-9a-f]{40}\s+#\s*v\d+\.\d+\.\d+", linha), f"{arq}: {linha}"


def test_trilha_de_exemplo_integra():
    """P2.7: a trilha de exemplo (também conferida na CI) passa no verificar-trilha."""
    from conftest import rodar
    r = rodar("estado.py", "verificar-trilha", str(REPO / "examples" / "audit-exemplo.jsonl"), cwd=REPO)
    assert r.returncode == 0 and "íntegra" in r.stdout, r.stdout


def test_verificar_trilha_de_arquivo_inexistente_e_erro(tmp_path):
    from conftest import rodar
    r = rodar("estado.py", "verificar-trilha", str(tmp_path / "nao-existe.jsonl"), cwd=tmp_path)
    assert r.returncode == 2 and "não encontrada" in r.stdout
