import json

from conftest import REPO, rodar

SPEC = """# f
## Requisitos (numerados, verificáveis)
- R1: lista câmeras do tenant
- R2: pagina resultados
## Critérios de aceite (viram testes)
- CA1 (R1): lista vazia retorna []
- CA2 (R1, R2): limit 2 retorna 2
"""


def feature(tmp_path, spec=SPEC, mapa=None, teste="def test_lista():\n    pass\n"):
    pasta = tmp_path / ".sentinela" / "f"
    pasta.mkdir(parents=True)
    (pasta / "spec.md").write_text(spec)
    if mapa is not None:
        (pasta / "testes.md").write_text(mapa)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_cam.py").write_text(teste)
    return rodar("check-trace.py", ".sentinela/f", cwd=tmp_path)


def test_trace_aprovado(tmp_path):
    r = feature(tmp_path, mapa="| CA1 | tests/test_cam.py::test_lista |\n| CA2 | tests/test_cam.py::test_lista |\n")
    assert r.returncode == 0, r.stdout


def test_trace_reprova(tmp_path):
    spec = SPEC + "- CA3: sem requisito\n"
    spec = spec.replace("- R2: pagina resultados", "- R2: pagina resultados\n- R3: órfão")
    r = feature(tmp_path, spec=spec, mapa="| CA1 | tests/test_cam.py::test_nao_existe |\n| CA9 | tests/test_cam.py |\n")
    assert r.returncode == 1
    for trecho in ("R3 sem critério", "CA3 não cita", "CA1: teste não encontrado", "CA2 ausente", "AVISO: CA9"):
        assert trecho in r.stdout


def test_trace_sem_testes_md(tmp_path):
    r = feature(tmp_path)
    assert r.returncode == 1 and "testes.md não encontrado" in r.stdout


def test_trace_spec_sem_ids(tmp_path):
    assert feature(tmp_path, spec="# f\n## Requisitos\n- lista\n").returncode == 2


def test_check_imports_reprova_fixture():
    fixture = REPO / "evals" / "fixture-api"
    r = rodar("check-imports.sh", "app/domain", "app/application", cwd=fixture)
    assert r.returncode == 1
    assert "app/domain/camera.py" in r.stdout and "listar_cameras.py" in r.stdout


CONTRATO = {
    "openapi": "3.1.0",
    "servers": [{"url": "https://api.exemplo.com/v1"}],
    "security": [{"bearer": []}],
    "paths": {"/cameras": {"get": {
        "parameters": [{"name": "limit", "in": "query", "schema": {"type": "integer", "maximum": 100}}],
        "responses": {
            "200": {"description": "ok"},
            "401": {"description": "erro", "content": {"application/problem+json": {"schema": {"type": "object"}}}},
        },
    }}},
}


def test_check_openapi(tmp_path):
    bom = tmp_path / "bom.json"
    bom.write_text(json.dumps(CONTRATO))
    assert rodar("check-openapi.py", bom).returncode == 0
    ruim = json.loads(json.dumps(CONTRATO))
    del ruim["security"]
    del ruim["paths"]["/cameras"]["get"]["parameters"]
    (tmp_path / "ruim.json").write_text(json.dumps(ruim))
    assert rodar("check-openapi.py", tmp_path / "ruim.json").returncode == 1
    (tmp_path / "invalido.json").write_text("{")
    assert rodar("check-openapi.py", tmp_path / "invalido.json").returncode == 2
