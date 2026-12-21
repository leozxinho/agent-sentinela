"""varrer.py, aceitos.py, sarif.py e padroes.json."""
import datetime
import json
import re
import subprocess

import pytest
from conftest import REPO, SCRIPTS, rodar

REF = REPO / "skills" / "sentinela" / "references"
PADROES = json.loads((REF / "verificacoes" / "padroes.json").read_text())["padroes"]
IDS_CATALOGO = {m for f in (REF / "verificacoes").glob("*.md")
                for m in re.findall(r"^\| ([a-z]+-\d{3}) ", f.read_text(), re.M)}


@pytest.mark.parametrize("p", PADROES, ids=lambda p: p["ids"][0] + ":" + p["arquivos"][0])
def test_padrao_casa_exemplo_e_nao_casa_contraexemplo(p):
    r = re.compile(p["regex"], re.I if "i" in p.get("flags", "") else 0)
    assert r.search(p["exemplo"]), "exemplo positivo não casou"
    assert not r.search(p["nao"]), "contraexemplo casou"
    assert set(p["ids"]) <= IDS_CATALOGO
    assert p.get("escopo", "codigo") in ("codigo", "testes", "todos")


def escrever(base, arquivos):
    for nome, conteudo in arquivos.items():
        f = base / nome
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(conteudo)


PROJETO = {
    "app/api.py": 'def busca(db, nome):\n    return db.execute(text(f"SELECT * FROM t WHERE n = \'{nome}\'"))\n',
    "app/ok.py": "x = requests.get(url, timeout=5)\n",
    "web/Lista.tsx": "itens.map((it, i) => <Li key={i} />)\nconsole.log(it)\n",
    "Dockerfile": "FROM node:latest\nCMD npm start\n",
    "tests/test_x.py": "import time\ntime.sleep(1)\n",
    "node_modules/lib/a.js": "eval(x)\n",
}


def ids(saida):
    return sorted({a["id"] for a in json.loads(saida)})


def test_varre_projeto_e_respeita_areas(tmp_path):
    escrever(tmp_path, PROJETO)
    r = rodar("varrer.py", ".", "--todos", "--json", cwd=tmp_path)
    assert r.returncode == 1  # há CRITICAL
    assert ids(r.stdout) == ["eng-018", "front-014", "front-046", "ops-001", "ops-008", "qa-020"]
    # só DevOps: nada de backend/front, e sem HIGH não reprova
    r = rodar("varrer.py", ".", "--papeis", "devops", "--json", cwd=tmp_path)
    assert r.returncode == 0 and ids(r.stdout) == ["ops-001", "ops-008"]
    # o primeiro id é sempre de uma área escolhida
    r = rodar("varrer.py", ".", "--papeis=backend", "--json", cwd=tmp_path)
    assert ids(r.stdout) == ["back-013"]


def test_resumo_grava_detalhe_e_imprime_um_bloco_por_id(tmp_path):
    escrever(tmp_path, PROJETO)
    completo = rodar("varrer.py", ".", "--todos", "--json", "--falhar-em", "nunca", cwd=tmp_path).stdout
    r = rodar("varrer.py", ".", "--todos", "--resumo", "--falhar-em", "nunca", cwd=tmp_path)
    assert r.returncode == 0 and len(r.stdout) < len(completo)
    detalhe = json.loads((tmp_path / ".sentinela" / "varredura.json").read_text())
    assert sorted({a["id"] for a in detalhe}) == ids(completo)
    for id_ in ids(completo):
        assert sum(linha.startswith(id_ + " [") for linha in r.stdout.splitlines()) == 1, id_
    r = rodar("varrer.py", ".", "--todos", "--resumo", "saida.json", "--falhar-em", "nunca", cwd=tmp_path)
    assert (tmp_path / "saida.json").is_file() and "Detalhe: saida.json" in r.stdout


def test_sev_e_falhar_em(tmp_path):
    escrever(tmp_path, PROJETO)
    r = rodar("varrer.py", ".", "--todos", "--sev", "critical", "--json", "--falhar-em", "nunca", cwd=tmp_path)
    assert r.returncode == 0 and ids(r.stdout) == ["eng-018"]
    assert rodar("varrer.py", ".", "--todos", "--sev", "xyz", cwd=tmp_path).returncode == 2


sem_yaml = pytest.mark.skipif(__import__("importlib").util.find_spec("yaml") is None, reason="PyYAML ausente")


@sem_yaml
def test_aceites_do_ignore_yml(tmp_path):
    escrever(tmp_path, PROJETO)
    amanha = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
    escrever(tmp_path, {".sentinela/ignore.yml": f"""
- id: front-014
  arquivo: web/*.tsx
  motivo: lista estática, nunca reordena
  aceito_por: time
  expira: {amanha}
- id: ops-*
  arquivo: Dockerfile
  motivo: imagem só de desenvolvimento
  expira: {amanha}
- id: eng-018
  arquivo: app/api.py
  motivo: tentativa de aceitar CRITICAL
  expira: {amanha}
- area: Segurança
  regra: IDOR em GET /x
  arquivo: app/api.py
  motivo: entrada só para o agente
  expira: {amanha}
"""})
    r = rodar("varrer.py", ".", "--todos", "--json", cwd=tmp_path)
    itens = json.loads(r.stdout)
    assert {a["id"] for a in itens if a.get("aceite")} == {"front-014", "ops-001", "ops-008"}
    critico = next(a for a in itens if a["id"] == "eng-018")
    assert not critico.get("aceite") and critico["aceito_pelo_usuario"]
    assert r.returncode == 1  # CRITICAL aceito continua reprovando
    assert rodar("aceitos.py", "validar", cwd=tmp_path).returncode == 0


@sem_yaml
def test_aceite_vencido_volta_a_contar(tmp_path):
    escrever(tmp_path, PROJETO)
    escrever(tmp_path, {".sentinela/ignore.yml":
                        "- id: front-046\n  arquivo: web/Lista.tsx\n  motivo: temporário\n  expira: 2020-01-01\n"})
    r = rodar("varrer.py", ".", "--papeis", "frontend", cwd=tmp_path)
    assert "front-046" in r.stdout and "aceite vencido" in r.stdout
    v = rodar("aceitos.py", "validar", cwd=tmp_path)
    assert v.returncode == 1 and "VENCIDA" in v.stdout


@sem_yaml
@pytest.mark.parametrize("entrada, erro", [
    ("- id: eng-018\n  arquivo: a.py\n  expira: 2030-01-01\n", "falta motivo"),
    ("- id: eng-018\n  arquivo: a.py\n  motivo: x\n", "falta expira"),
    ("- arquivo: a.py\n  motivo: x\n  expira: 2030-01-01\n", "id (ou area + regra)"),
    ("- id: eng-018\n  arquivo: a.py\n  motivo: x\n  expira: 31/12/2030\n", "AAAA-MM-DD"),
    ("chave: valor\n", "lista de entradas"),
])
def test_aceitos_recusa_entrada_invalida(tmp_path, entrada, erro):
    escrever(tmp_path, {".sentinela/ignore.yml": entrada})
    r = rodar("aceitos.py", "validar", cwd=tmp_path)
    assert r.returncode == 1 and erro in r.stdout


@sem_yaml
def test_entrada_invalida_nao_aceita_nada(tmp_path):
    escrever(tmp_path, PROJETO)
    escrever(tmp_path, {".sentinela/ignore.yml": "- id: ops-*\n  arquivo: Dockerfile\n  expira: 2030-01-01\n"})
    itens = json.loads(rodar("varrer.py", ".", "--papeis", "devops", "--json", cwd=tmp_path).stdout)
    assert not any(a.get("aceite") for a in itens) and all(a.get("aceite_vencido") for a in itens)


def test_diff_so_arquivos_alterados(tmp_path):
    def g(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@t")
    g("config", "user.name", "t")
    escrever(tmp_path, {"Dockerfile": "FROM node:latest\n"})
    g("add", ".")
    g("commit", "-qm", "base")
    g("checkout", "-qb", "feat")
    escrever(tmp_path, {"app/api.py": PROJETO["app/api.py"]})
    r = rodar("varrer.py", "--todos", "--diff", "main", "--json", cwd=tmp_path)
    assert ids(r.stdout) == ["eng-018"]
    assert rodar("varrer.py", "--todos", "--diff", "--output=x", cwd=tmp_path).returncode == 2
    assert rodar("varrer.py", "--todos", "--diff", "nao-existe", cwd=tmp_path).returncode == 2


def test_padroes_e_catalogo_do_projeto(tmp_path):
    escrever(tmp_path, {
        ".sentinela/verificacoes/backend.md":
            "| id | tema | sev | verificação | como detectar |\n|---|---|---|---|---|\n"
            "| proj-001 | Regra do time | HIGH | Não use o cliente HTTP legado | `legacy_http` |\n",
        ".sentinela/verificacoes/padroes.json": json.dumps({"padroes": [
            {"ids": ["proj-001"], "arquivos": ["*.py"], "regex": r"\blegacy_http\b"}]}),
        "app/x.py": "import legacy_http\n",
    })
    r = rodar("varrer.py", ".", "--papeis", "backend", "--json", cwd=tmp_path)
    assert r.returncode == 1 and ids(r.stdout) == ["proj-001"]
    res = json.loads(rodar("papeis.py", "resolver", "backend", cwd=tmp_path).stdout)
    assert any(c.get("projeto") and c["total"] == 1 for c in res["verificacoes"])
    # sem a área backend, a regra do projeto não roda
    assert ids(rodar("varrer.py", ".", "--papeis", "devops", "--json", cwd=tmp_path).stdout) == []


def test_sarif_valido(tmp_path):
    escrever(tmp_path, PROJETO)
    rodar("varrer.py", ".", "--todos", "--sarif", "s.sarif", cwd=tmp_path)
    d = json.loads((tmp_path / "s.sarif").read_text())
    run = d["runs"][0]
    regras = {r["id"]: r for r in run["tool"]["driver"]["rules"]}
    assert d["version"] == "2.1.0" and regras["eng-018"]["properties"]["security-severity"] == "9.5"
    res = next(x for x in run["results"] if x["ruleId"] == "eng-018")
    assert res["level"] == "error" and res["locations"][0]["physicalLocation"]["region"]["startLine"] == 2
    assert run["tool"]["driver"]["rules"][res["ruleIndex"]]["id"] == "eng-018"
    # sarif.py a partir de achados do agente; aceitos ficam de fora
    (tmp_path / "a.json").write_text(json.dumps([
        {"id": "back-002", "sev": "CRITICAL", "arquivo": "./app/x.py", "linha": 3, "mensagem": "IDOR"},
        {"id": "ux-015", "sev": "HIGH", "arquivo": "web/a.tsx", "linha": 1, "mensagem": "x", "aceite": "ok"},
    ]))
    r = rodar("sarif.py", "a.json", cwd=tmp_path)
    out = json.loads(r.stdout)["runs"][0]
    assert r.returncode == 0 and [x["ruleId"] for x in out["results"]] == ["back-002"]
    assert out["results"][0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "app/x.py"
    assert rodar("sarif.py", "nao-existe.json", cwd=tmp_path).returncode == 2


def test_hooks_do_pre_commit_apontam_para_scripts_existentes():
    texto = (REPO / ".pre-commit-hooks.yaml").read_text()
    for entry in re.findall(r"entry: (\S+)", texto):
        assert (REPO / entry).is_file() and (REPO / entry).stat().st_mode & 0o111, entry
    assert (SCRIPTS / "varrer.py").is_file()
