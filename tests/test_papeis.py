"""papeis.py e consistência entre papeis.json, skills, scripts e a tabela de etapas do agente."""
import json
import re

import pytest
from conftest import REPO, SCRIPTS, rodar

DADOS = json.loads((REPO / "skills" / "sentinela" / "references" / "papeis.json").read_text())


def resolver(*args, cwd=None):
    r = rodar("papeis.py", "resolver", *args, cwd=cwd)
    return r.returncode, (json.loads(r.stdout) if r.returncode == 0 else r.stdout)


def test_skills_e_scripts_referenciados_existem():
    for n, e in DADOS["etapas"].items():
        assert (REPO / "skills" / e["skill"] / "SKILL.md").is_file(), f"etapa {n}: {e['skill']}"
    for pid, p in DADOS["papeis"].items():
        for s in p["skills_extra"] + p["dev_validacao"]:
            assert (REPO / "skills" / s / "SKILL.md").is_file(), f"{pid}: {s}"
        for s in p["scripts"]:
            assert (SCRIPTS / s).is_file(), f"{pid}: {s}"
        assert all(str(n) in DADOS["etapas"] for n in p["etapas"]), pid


def test_toda_etapa_tem_papel_e_todo_papel_esta_no_menu():
    cobertas = {n for p in DADOS["papeis"].values() for n in p["etapas"]}
    assert cobertas == {int(n) for n in DADOS["etapas"]} - {0}
    no_menu = [pid for m in DADOS["menu"] for pid in m["papeis"]]
    assert sorted(no_menu) == sorted(DADOS["papeis"]) and len(no_menu) == len(set(no_menu))


def test_menu_cabe_no_askuserquestion():
    menu = json.loads(rodar("papeis.py", "menu").stdout)["questions"]
    assert 1 <= len(menu) <= 4
    for q in menu:
        assert q["multiSelect"] is True and len(q["header"]) <= 12
        assert 2 <= len(q["options"]) <= 4
        assert all(o["label"] and o["description"] for o in q["options"])


def test_tabela_do_agente_bate_com_papeis_json():
    agente = (REPO / "agents" / "sentinela.md").read_text()
    linhas = dict(re.findall(r"^\| (\d+) \| [^|]+ \| ([a-z-]+)", agente, re.M))
    assert linhas == {n: e["skill"] for n, e in DADOS["etapas"].items()}


@pytest.mark.parametrize("selecao, esperado", [
    (["backend,qa"], ["backend", "qa"]),
    (["6", "3"], ["backend", "qa"]),
    (["Desenvolvedor backend, QA"], ["backend", "qa"]),
    (["desenvolvedor BACKEND"], ["backend"]),
    (["Arquiteto de software"], ["arquiteto"]),
    (["ui/ux"], ["uiux"]),
    (["uiux, uiux"], ["uiux"]),
    (["Todas as áreas"], list(DADOS["papeis"])),
    (["todos"], list(DADOS["papeis"])),
])
def test_resolver_aceita_formas_da_selecao(selecao, esperado):
    rc, saida = resolver(*selecao)
    assert rc == 0, saida
    assert saida["papeis"] == esperado


def test_resolver_monta_etapas_skills_e_flags():
    _, s = resolver("frontend,uiux")
    assert [e["numero"] for e in s["etapas"]] == [0, 2, 6, 10, 11, 12]
    assert {"frontend-auditor", "ux-auditor", "seo", "project-orchestrator"} <= set(s["skills"])
    assert "architecture-auditor" not in s["skills"] and s["propostas_arquitetura"] is False
    assert s["areas"] == ["bugs", "performance", "frontend", "seo", "ux"]
    _, a = resolver("arquiteto")
    assert a["propostas_arquitetura"] is True and 9 in [e["numero"] for e in a["etapas"]]
    _, t = resolver("todos")
    assert t["todos"] is True and len(t["etapas"]) == len(DADOS["etapas"])


@pytest.mark.parametrize("selecao", ["", "xyz", "9", "0", "backend, fullstack"])
def test_resolver_recusa_selecao_invalida(selecao):
    assert resolver(selecao)[0] == 2


def test_salvar_e_salvo(projeto):
    assert rodar("papeis.py", "salvo", cwd=projeto).stdout == ""
    assert rodar("papeis.py", "salvar", "QA, devops", cwd=projeto).stdout.strip() == "qa,devops"
    assert rodar("papeis.py", "salvo", cwd=projeto).stdout.strip() == "qa,devops"
    (projeto / ".sentinela" / "papeis.json").write_text('{"papeis": ["qa", "removido"]}')
    assert rodar("papeis.py", "salvo", cwd=projeto).stdout.strip() == "qa"


CATALOGOS = REPO / "skills" / "sentinela" / "references"


@pytest.mark.parametrize("papel", list(DADOS["papeis"]))
def test_catalogo_tem_50_verificacoes_validas(papel):
    import importlib.util
    spec = importlib.util.spec_from_file_location("papeis", SCRIPTS / "papeis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    arquivo = CATALOGOS / DADOS["papeis"][papel]["verificacoes"]
    itens = mod.verificacoes(arquivo)
    linhas_tabela = [li for li in arquivo.read_text().splitlines() if re.match(r"^\| [a-z]+-\d{3} ", li)]
    assert len(itens) == len(linhas_tabela), "linha da tabela que o parser não reconhece (| sem escape?)"
    assert len(itens) >= 50
    ids = [i["id"] for i in itens]
    prefixo = ids[0].split("-")[0]
    assert ids == [f"{prefixo}-{n:03d}" for n in range(1, len(ids) + 1)]
    for script in set(re.findall(r"`([\w-]+\.(?:py|sh))`", arquivo.read_text())):
        assert (SCRIPTS / script).is_file(), f"{papel}: {script}"


def test_prefixos_dos_catalogos_sao_unicos():
    prefixos = []
    for p in DADOS["papeis"].values():
        texto = (CATALOGOS / p["verificacoes"]).read_text()
        prefixos.append(re.search(r"^\| ([a-z]+)-001 ", texto, re.M).group(1))
    assert len(prefixos) == len(set(prefixos))


def test_cli_verificacoes_filtra_por_severidade():
    r = rodar("papeis.py", "verificacoes", "devops", "--sev", "critical")
    assert r.returncode == 0
    linhas = [li for li in r.stdout.splitlines() if li.startswith("ops-")]
    assert linhas and all("[CRITICAL]" in li for li in linhas)
    assert rodar("papeis.py", "verificacoes", "devops", "--sev", "xyz").returncode == 2


def test_ordem_de_execucao_do_agente_cobre_todas_as_etapas_com_estrutura_primeiro():
    agente = (REPO / "agents" / "sentinela.md").read_text()
    m = re.search(r"\*\*ordem de execução\*\* é: \*\*([\d →]+)\*\*", agente)
    ordem = [int(n) for n in m.group(1).split("→")]
    assert sorted(ordem) == sorted(int(n) for n in DADOS["etapas"])
    assert ordem[:3] == [0, 9, 8], "arquitetura e simplicidade vêm logo após a contextualização"


def test_resolver_curto_e_menor_e_tem_o_essencial():
    completo = rodar("papeis.py", "resolver", "backend,qa")
    curto = rodar("papeis.py", "resolver", "backend,qa", "--curto")
    assert curto.returncode == 0 and len(curto.stdout) < len(completo.stdout) / 2
    for trecho in ("Áreas: Desenvolvedor backend, QA", "2 Bugs [bug-hunter]", "Propostas de arquitetura: não"):
        assert trecho in curto.stdout, trecho
