"""check-openapi-diff.py: motor interno, modo git (worktree), consumidores, oasdiff."""
import copy
import json
import os
import shutil
import subprocess

import pytest
from conftest import rodar

SCRIPT = "check-openapi-diff.py"


def contrato(paths, security=None):
    c = {"openapi": "3.1.0", "info": {"title": "t", "version": "1"}, "paths": paths}
    if security is not None:
        c["security"] = security
    return c


def get(params=None, schema=None, status="200", **extra):
    op = {"responses": {status: {"description": "ok"}}}
    if schema is not None:
        op["responses"][status]["content"] = {"application/json": {"schema": schema}}
    if params:
        op["parameters"] = params
    op.update(extra)
    return op


CAMERA = {"type": "object", "required": ["id", "nome"], "properties": {
    "id": {"type": "string"}, "nome": {"type": "string"}, "status": {"type": "string", "enum": ["on", "off"]}}}
PID = {"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}
BASE = contrato({"/cameras/{id}": {"get": get([PID], CAMERA)}, "/antiga": {"get": get()}})


def comparar(tmp_path, base, atual, *extra, motor="--interno"):
    (tmp_path / "base.json").write_text(json.dumps(base))
    (tmp_path / "atual.json").write_text(json.dumps(atual))
    args = ["atual.json", "--base-arquivo", "base.json", "--json", *extra] + ([motor] if motor else [])
    r = rodar(SCRIPT, *args, cwd=tmp_path)
    assert r.returncode in (0, 1), r.stdout + r.stderr
    return r.returncode, json.loads(r.stdout)


def quebras(saida):
    return [f"{a['rota']}: {a['mensagem']}" for a in saida["achados"] if a["nivel"] == "QUEBRA"]


def test_sem_mudanca(tmp_path):
    rc, saida = comparar(tmp_path, BASE, BASE)
    assert rc == 0 and saida["status"] == "SEM QUEBRA" and saida["achados"] == []


def test_adicoes_compativeis_nao_quebram(tmp_path):
    atual = copy.deepcopy(BASE)
    cam = atual["paths"]["/cameras/{id}"]["get"]
    cam["parameters"].append({"name": "campos", "in": "query", "schema": {"type": "string"}})
    cam["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["local"] = {"type": "string"}
    cam["responses"]["201"] = {"description": "novo"}
    atual["paths"]["/nova"] = {"post": get()}
    rc, saida = comparar(tmp_path, BASE, atual)
    assert rc == 0, saida


def test_renomear_parametro_de_path_nao_quebra(tmp_path):
    atual = contrato({"/cameras/{cameraId}": {"get": get([PID | {"name": "cameraId"}], CAMERA)}, "/antiga": {"get": get()}})
    rc, saida = comparar(tmp_path, BASE, atual)
    assert rc == 0, saida


@pytest.mark.parametrize("mudar, esperado", [
    (lambda c: c["paths"].pop("/antiga"), "GET /antiga: rota removida"),
    (lambda c: c["paths"]["/cameras/{id}"]["get"]["parameters"].append(
        {"name": "tenant", "in": "query", "required": True, "schema": {"type": "string"}}), "query 'tenant' novo"),
    (lambda c: c["paths"]["/cameras/{id}"]["get"]["parameters"][0]["schema"].update(type="integer"),
     "parâmetro path '#1': tipo alterado"),
    (lambda c: c["paths"]["/cameras/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
     ["properties"].pop("nome"), "campo 'nome' removido"),
    (lambda c: c["paths"]["/cameras/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
     ["required"].remove("nome"), "'nome' deixou de ser obrigatório"),
    (lambda c: c["paths"]["/cameras/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
     ["properties"]["id"].update(type="integer"), "resposta 200.id: tipo alterado"),
    (lambda c: c["paths"]["/cameras/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
     ["properties"]["status"]["enum"].append("erro"), "valores de enum novos"),
    (lambda c: c["paths"]["/cameras/{id}"]["get"]["responses"].update({"202": c["paths"]["/cameras/{id}"]["get"]
     ["responses"].pop("200")}), "resposta 200 removida"),
    (lambda c: c.update(security=[{"bearer": []}]), "passou a exigir autenticação"),
])
def test_quebras_detectadas(tmp_path, mudar, esperado):
    atual = copy.deepcopy(BASE)
    mudar(atual)
    rc, saida = comparar(tmp_path, BASE, atual)
    assert rc == 1
    assert any(esperado in q for q in quebras(saida)), quebras(saida)


def test_request(tmp_path):
    corpo = {"required": False, "content": {"application/json": {"schema": {
        "type": "object", "properties": {"nome": {"type": "string"}, "tipo": {"type": "string", "enum": ["a", "b"]}}}}}}
    base = contrato({"/cameras": {"post": get(requestBody=corpo)}})
    atual = copy.deepcopy(base)
    novo = atual["paths"]["/cameras"]["post"]["requestBody"]
    novo["required"] = True
    novo["content"]["application/json"]["schema"]["required"] = ["nome"]
    novo["content"]["application/json"]["schema"]["properties"]["tipo"]["enum"] = ["a"]
    rc, saida = comparar(tmp_path, base, atual)
    q = " | ".join(quebras(saida))
    assert rc == 1
    for trecho in ("corpo da requisição passou a ser obrigatório", "'nome' passou a ser obrigatório",
                   "request.tipo: valores de enum removidos"):
        assert trecho in q


def test_extensible_enum_nao_quebra(tmp_path):
    base = copy.deepcopy(BASE)
    props = base["paths"]["/cameras/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"]
    props["status"]["x-extensible-enum"] = True
    atual = copy.deepcopy(base)
    atual["paths"]["/cameras/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"][
        "status"]["enum"].append("erro")
    assert comparar(tmp_path, base, atual)[0] == 0


def test_ref_relativo_em_outro_arquivo(tmp_path):
    for pasta, cam in (("base", CAMERA), ("atual", {**CAMERA, "properties": {"id": {"type": "string"}}})):
        (tmp_path / pasta).mkdir()
        (tmp_path / pasta / "schemas.json").write_text(json.dumps({"Camera": cam}))
        c = contrato({"/c": {"get": get(schema={"$ref": "schemas.json#/Camera"})}})
        (tmp_path / pasta / "openapi.json").write_text(json.dumps(c))
    r = rodar(SCRIPT, "atual/openapi.json", "--base-arquivo", "base/openapi.json", "--interno", cwd=tmp_path)
    assert r.returncode == 1 and "campo 'nome' removido" in r.stdout


def test_consumidores(tmp_path):
    (tmp_path / "api-consumers.yaml").write_text(
        "- rota: GET /cameras/{cameraId}\n  consumidores: [app-mobile]\n- rota: /cameras/{x}\n  consumidores: [relatorios]\n")
    atual = copy.deepcopy(BASE)
    atual["paths"].pop("/antiga")
    atual["paths"]["/cameras/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"].pop("nome")
    rc, saida = comparar(tmp_path, BASE, atual)
    assert rc == 1
    assert saida["consumidores_afetados"] == ["app-mobile", "relatorios"]
    assert saida["rotas_sem_consumidores"] == ["GET /antiga"]


# ------------------------------------------------------------------ modo git
def git(cwd, *args):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd, check=True,
                   capture_output=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "openapi.json").write_text(json.dumps(BASE))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    git(tmp_path, "checkout", "-qb", "feat")
    return tmp_path


def worktrees(cwd):
    return subprocess.run(["git", "worktree", "list"], cwd=cwd, capture_output=True, text=True, check=True).stdout


def test_git_base_padrao_e_limpeza(repo):
    atual = copy.deepcopy(BASE)
    atual["paths"].pop("/antiga")
    (repo / "api" / "openapi.json").write_text(json.dumps(atual))
    r = rodar(SCRIPT, "api/openapi.json", "--interno", cwd=repo)
    assert r.returncode == 1 and "GET /antiga: rota removida" in r.stdout and "merge-base" in r.stdout
    assert len(worktrees(repo).strip().splitlines()) == 1


def test_git_usa_merge_base(repo):
    git(repo, "checkout", "-q", "main")
    atual = copy.deepcopy(BASE)
    atual["paths"]["/nova-na-main"] = {"get": get()}
    (repo / "api" / "openapi.json").write_text(json.dumps(atual))
    git(repo, "commit", "-qam", "rota nova na main")
    git(repo, "checkout", "-q", "feat")
    r = rodar(SCRIPT, "api/openapi.json", "main", "--interno", cwd=repo)
    assert r.returncode == 0, r.stdout   # a rota da main não "some" na branch


def test_git_contrato_novo(repo):
    (repo / "api" / "v2.json").write_text(json.dumps(BASE))
    r = rodar(SCRIPT, "api/v2.json", "main", "--interno", cwd=repo)
    assert r.returncode == 0 and "contrato novo" in r.stdout


@pytest.mark.parametrize("ref", ["-x", "--output=saida.txt", "naoexiste"])
def test_git_ref_invalida(repo, ref):
    r = rodar(SCRIPT, "api/openapi.json", ref, "--interno", cwd=repo)
    assert r.returncode == 2
    assert not (repo / "saida.txt").exists()


def test_contrato_fora_do_repo(repo, tmp_path_factory):
    fora = tmp_path_factory.mktemp("fora") / "c.json"
    fora.write_text(json.dumps(BASE))
    assert rodar(SCRIPT, str(fora), "main", cwd=repo).returncode == 2


# ------------------------------------------------------------------ oasdiff
SAIDA_OASDIFF = [
    {"id": "api-path-removed-without-deprecation", "text": "API path removed without deprecation", "level": 3,
     "operation": "GET", "path": "/antiga"},
    {"id": "x-aviso", "text": "aviso", "level": 2, "operation": "GET", "path": "/cameras/{id}"},
    {"id": "x-info", "text": "info", "level": 1, "operation": "GET", "path": "/cameras/{id}"},
]


def test_usa_oasdiff_do_path(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    falso = bin_ / "oasdiff"
    falso.write_text(f"#!/bin/sh\ncat <<'EOF'\n{json.dumps(SAIDA_OASDIFF)}\nEOF\n")
    falso.chmod(0o755)
    (tmp_path / "base.json").write_text(json.dumps(BASE))
    (tmp_path / "atual.json").write_text(json.dumps(BASE))
    r = rodar(SCRIPT, "atual.json", "--base-arquivo", "base.json", "--json", cwd=tmp_path,
              env={"PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}"})
    saida = json.loads(r.stdout)
    assert r.returncode == 1 and saida["motor"] == "oasdiff"
    assert [(a["rota"], a["nivel"]) for a in saida["achados"]] == [("GET /antiga", "QUEBRA"), ("GET /cameras/{id}", "AVISO")]


@pytest.mark.skipif(not shutil.which("oasdiff"), reason="oasdiff não instalado")
def test_paridade_com_oasdiff(tmp_path):
    atual = copy.deepcopy(BASE)
    atual["paths"].pop("/antiga")
    cam = atual["paths"]["/cameras/{id}"]["get"]
    cam["parameters"].append({"name": "tenant", "in": "query", "required": True, "schema": {"type": "string"}})
    props = cam["responses"]["200"]["content"]["application/json"]["schema"]
    props["properties"].pop("nome")
    props["required"].remove("nome")
    props["properties"]["id"]["type"] = "integer"
    _, interno = comparar(tmp_path, BASE, atual)
    _, oas = comparar(tmp_path, BASE, atual, motor=None)
    assert oas["motor"] == "oasdiff"
    rotas = lambda s: sorted(a["rota"] for a in s["achados"] if a["nivel"] == "QUEBRA")  # noqa: E731
    assert rotas(interno) == rotas(oas)
