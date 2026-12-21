"""Ideias do AI-DLC: revisão independente e congelamento, volta controlada, perfis, linha de status,
rastreabilidade (RNF, rotas, origem), ADR, memória, base de conhecimento e ponte com o AI-DLC."""
import json
import subprocess

import pytest
from conftest import rodar, responder, trilha


# ------------------------------------------------------------ estado: revisão e congelamento
def ate_etapa(estado, projeto, n, perfil="feature"):
    """Leva a feature 'f' até a etapa n (aprovando 1-3; 3 pulada se n > 3)."""
    assert estado("init", "f", "--perfil", perfil).returncode == 0
    while True:
        st = json.loads((projeto / ".sentinela" / "f" / "estado.json").read_text())
        if st["atual"] >= n:
            return
        atual = st["atual"]
        if atual == 3:
            assert estado("pular", "f", "3", "sem HTTP").returncode == 0
            continue
        assert estado("gate", "f", "ok", "--manual", "mecânica do teste").returncode == 0
        if atual in (1, 2, 3):
            estado("pedir-aprovacao", "f", "x")
            responder(projeto)
            assert estado("aprovar", "f", "ok").returncode == 0
        r = estado("avancar", "f")
        assert r.returncode == 0, r.stdout


def artefato(projeto, nome="dominio.py", texto="class Camera: ...\n"):
    (projeto / nome).write_text(texto)
    return nome


def test_etapa_com_revisao_exige_revisao_antes_de_avancar(estado, projeto):
    ate_etapa(estado, projeto, 4)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    r = estado("avancar", "f")
    assert r.returncode == 1 and "revisão independente" in r.stdout
    assert "revisão independente" in estado("status", "f").stdout


def test_revisao_pronto_congela_e_hash_muda_recusa(estado, projeto):
    ate_etapa(estado, projeto, 4)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    a = artefato(projeto)
    assert estado("revisar", "f", "pronto", "ok", a).returncode == 0
    (projeto / a).write_text("class Camera: mudou\n")
    r = estado("avancar", "f")
    assert r.returncode == 1 and "mudou depois da revisão" in r.stdout
    (projeto / a).write_text("class Camera: ...\n")
    assert estado("avancar", "f").returncode == 0
    eventos = [e["evento"] for e in trilha(projeto)]
    assert "revisao_pronto" in eventos


def test_revisao_exige_gate_e_artefato_existente(estado, projeto):
    ate_etapa(estado, projeto, 4)
    assert "gate" in estado("revisar", "f", "pronto", "x", "nao.py").stdout
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    assert estado("revisar", "f", "pronto", "x", "nao.py").returncode == 2
    assert estado("revisar", "f", "pronto", "x", "../fora.py").returncode == 2


def test_tres_nao_pronto_viram_pendencias_que_exigem_aprovacao(estado, projeto):
    ate_etapa(estado, projeto, 4)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    a = artefato(projeto)
    for _ in range(2):
        assert "NÃO PRONTO" in estado("revisar", "f", "nao-pronto", "faltou", a).stdout
        assert estado("avancar", "f").returncode == 1
    r = estado("revisar", "f", "nao-pronto", "ainda falta", a)
    assert "PENDÊNCIAS" in r.stdout
    r = estado("avancar", "f")
    assert r.returncode == 1 and "pendências" in r.stdout
    assert estado("pedir-aprovacao", "f", "pendências: x").returncode == 0
    responder(projeto)
    assert estado("aprovar", "f", "aceito").returncode == 0
    assert estado("avancar", "f").returncode == 0


def test_etapa_3_revisao_antes_do_pedido_de_aprovacao(estado, projeto):
    ate_etapa(estado, projeto, 3)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    r = estado("pedir-aprovacao", "f", "contrato")
    assert r.returncode == 1 and "revisão independente" in r.stdout
    a = artefato(projeto, "openapi.yaml", "openapi: 3.1.0\n")
    estado("revisar", "f", "pronto", "ok", a)
    assert estado("pedir-aprovacao", "f", "contrato").returncode == 0
    (projeto / a).write_text("openapi: 3.1.0\n# depois\n")
    responder(projeto)
    r = estado("aprovar", "f", "ok")
    assert r.returncode == 1 and "mudou depois da revisão" in r.stdout


def test_descongelar_descarta_revisao_e_gate(estado, projeto):
    ate_etapa(estado, projeto, 4)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    estado("revisar", "f", "pronto", "ok", artefato(projeto))
    assert estado("descongelar", "f", "usuário pediu mudança").returncode == 0
    st = json.loads((projeto / ".sentinela" / "f" / "estado.json").read_text())
    assert "revisao" not in st["etapas"]["4"] and st["etapas"]["4"]["gate"] is None


def test_perfis_sem_revisao_nao_exigem(estado, projeto):
    ate_etapa(estado, projeto, 4, perfil="express")
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    assert estado("avancar", "f").returncode == 0
    assert estado("revisar", "f", "pronto", "x", artefato(projeto)).returncode == 1


@pytest.mark.parametrize("perfil, etapas", [("security-patch", [1, 4, 5, 6]), ("infra", [1, 2, 4, 5, 6]),
                                            ("migracao", [1, 2, 4, 5, 6])])
def test_perfis_novos(estado, projeto, perfil, etapas):
    assert estado("init", "f", "--perfil", perfil).returncode == 0
    st = json.loads((projeto / ".sentinela" / "f" / "estado.json").read_text())
    assert st["perfil_etapas"] == etapas


# ------------------------------------------------------------ guard: congelamento
def hook(projeto, ferramenta, entrada):
    return rodar("guard-escrita.py", entrada={"tool_name": ferramenta, "tool_input": entrada, "cwd": str(projeto)},
                 cwd=projeto)


def test_guard_bloqueia_artefato_congelado_mesmo_na_etapa_4(estado, projeto):
    ate_etapa(estado, projeto, 4)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    a = artefato(projeto)
    assert hook(projeto, "Write", {"file_path": str(projeto / a)}).returncode == 0  # antes da revisão: livre
    estado("revisar", "f", "pronto", "ok", a)
    r = hook(projeto, "Edit", {"file_path": str(projeto / a)})
    assert r.returncode == 2 and "congelado" in r.stderr
    assert hook(projeto, "Bash", {"command": f"sed -i s/a/b/ {a}"}).returncode == 2
    assert hook(projeto, "Write", {"file_path": str(projeto / "outro.py")}).returncode == 0
    assert any(e["evento"] == "escrita_congelada" for e in trilha(projeto))
    estado("descongelar", "f", "mudança pedida")
    assert hook(projeto, "Edit", {"file_path": str(projeto / a)}).returncode == 0


def test_guard_congela_artefato_dentro_de_sentinela(estado, projeto):
    ate_etapa(estado, projeto, 3)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    spec = projeto / ".sentinela" / "f" / "openapi.yaml"
    spec.write_text("openapi: 3.1.0\n")
    estado("revisar", "f", "pronto", "ok", ".sentinela/f/openapi.yaml")
    assert hook(projeto, "Write", {"file_path": str(spec)}).returncode == 2
    assert hook(projeto, "Write", {"file_path": str(projeto / ".sentinela" / "f" / "notas.md")}).returncode == 0


# ------------------------------------------------------------ voltar e statusline
def test_voltar_reabre_e_limita(estado, projeto):
    ate_etapa(estado, projeto, 6, perfil="express")
    assert estado("voltar", "f", "2", "x").returncode == 1  # 2 não é permitida
    assert estado("voltar", "f", "6", "x").returncode == 1  # não é anterior
    for i in range(3):
        r = estado("voltar", "f", "5", f"causa {i}")
        assert r.returncode == 0 and "Voltas:" in r.stdout
        estado("gate", "f", "ok", "--manual", "mecânica do teste")
        estado("avancar", "f")
    r = estado("voltar", "f", "5", "quarta")
    assert r.returncode == 1 and "BLOQUEADA" in r.stdout
    assert [e["evento"] for e in trilha(projeto)].count("voltou") == 3


def test_voltar_para_4_reabre_4_e_5(estado, projeto):
    ate_etapa(estado, projeto, 5, perfil="bugfix")
    estado("voltar", "f", "4", "modelagem errada")
    st = json.loads((projeto / ".sentinela" / "f" / "estado.json").read_text())
    assert st["atual"] == 4 and st["etapas"]["5"]["status"] == "pendente"
    assert st["etapas"]["1"]["status"] == "aprovada"


def test_statusline(estado, projeto):
    assert rodar("estado.py", "statusline", entrada={"workspace": {"current_dir": str(projeto)}}).stdout == ""
    ate_etapa(estado, projeto, 3)
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    sub = projeto / "src"
    sub.mkdir()
    r = rodar("estado.py", "statusline", entrada={"workspace": {"current_dir": str(sub)}})
    assert r.returncode == 0 and r.stdout.strip() == "sentinela ▶ f 3/6 contrato"
    assert rodar("estado.py", "statusline", entrada="lixo", cwd=projeto).returncode == 0


# ------------------------------------------------------------ check-trace
SPEC = """# f
## Requisitos
- R1: lista câmeras
## Requisitos não funcionais
- RNF1: p95 < 300 ms em GET /cameras; verificação: CA2
- RNF2: rápido
- RNF3: 99,9% em 30 dias; verificação: não validado (exige ambiente)
## Critérios de aceite
- CA1 (R1): lista vazia
- CA2 (RNF1): tempo medido no teste de carga
"""
OPENAPI = """openapi: 3.1.0
paths:
  /cameras:
    get:
      x-requisitos: [R1]
    post:
      summary: cria câmera
    delete:
      x-requisitos: [R9]
"""


def test_trace_rnf_rotas_e_origem(tmp_path):
    pytest.importorskip("yaml")
    pasta = tmp_path / ".sentinela" / "f"
    pasta.mkdir(parents=True)
    (pasta / "spec.md").write_text(SPEC)
    (pasta / "openapi.yaml").write_text(OPENAPI)
    (pasta / "estado.md").write_text("## Diagnóstico\n- usa FastAPI [código: app/main.py:1]\n- 50 rps [suposição]\n"
                                     "- tenant via header\n## Outro\n- livre\n")
    r = rodar("check-trace.py", ".sentinela/f", "--spec", cwd=tmp_path)
    assert r.returncode == 1
    out = r.stdout
    assert "RNF2 sem meta medível" in out and "RNF2 sem verificação" in out
    assert "RNF1 sem" not in out and "RNF3 sem" not in out
    assert "POST /cameras não cita requisito" in out and "DELETE /cameras cita requisito inexistente" in out
    assert "GET /cameras" not in out
    assert "diagnóstico sem origem: - tenant via header" in out and "1 suposição" in out
    assert "testes.md" not in out  # --spec não exige o mapa


# ------------------------------------------------------------ adr
def test_adr_numeracao_indice_e_substituicao(tmp_path):
    assert rodar("adr.py", "pasta", cwd=tmp_path).stdout.strip() == "docs/adr"
    r = rodar("adr.py", "novo", "Usar PostgreSQL para pedidos", cwd=tmp_path)
    assert r.returncode == 0 and r.stdout.strip() == "docs/adr/0001-usar-postgresql-para-pedidos.md"
    rodar("adr.py", "novo", "Eventos via outbox", "--status", "aceito", cwd=tmp_path)
    r = rodar("adr.py", "novo", "Trocar para DynamoDB", "--substitui", "1", cwd=tmp_path)
    assert r.stdout.strip().startswith("docs/adr/0003-")
    primeiro = (tmp_path / "docs/adr/0001-usar-postgresql-para-pedidos.md").read_text()
    assert "Substituído pelo [ADR-0003]" in primeiro
    assert "Substitui o [ADR-0001]" in (tmp_path / r.stdout.strip()).read_text()
    indice = (tmp_path / "docs/adr/index.md").read_text()
    assert indice.count("| [") == 3 and "Aceito" in indice
    assert rodar("adr.py", "status", "3", "aceito", cwd=tmp_path).returncode == 0
    assert "[Aceito]" in rodar("adr.py", "lista", cwd=tmp_path).stdout
    assert rodar("adr.py", "novo", "x", "--substitui", "9", cwd=tmp_path).returncode == 1
    assert rodar("adr.py", "novo", "", cwd=tmp_path).returncode == 2


def test_adr_respeita_pasta_e_estilo_existentes(tmp_path):
    d = tmp_path / "docs" / "decisions"
    d.mkdir(parents=True)
    (d / "ADR-007-antigo.md").write_text("# ADR-007: Antigo\n\n## Status\nAceito\n")
    r = rodar("adr.py", "novo", "Novo", cwd=tmp_path)
    assert r.stdout.strip() == "docs/decisions/ADR-008-novo.md"


# ------------------------------------------------------------ memória
def test_memoria_tres_niveis(tmp_path):
    org = tmp_path / "home" / "org.md"
    env = {"SENTINELA_ORG": str(org)}
    assert "Nenhuma regra" in rodar("memoria.py", "ler", cwd=tmp_path, env=env).stdout
    rodar("memoria.py", "adicionar", "org", "[obrigatório] nunca logar CPF", "--secao", "Segurança", cwd=tmp_path, env=env)
    rodar("memoria.py", "adicionar", "time", "testes com factory_boy", "--secao", "Testes", cwd=tmp_path, env=env)
    rodar("memoria.py", "adicionar", "projeto", "[api] paginação por cursor", cwd=tmp_path, env=env)
    rodar("memoria.py", "adicionar", "time", "fixtures por arquivo", "--secao", "Testes", cwd=tmp_path, env=env)
    out = rodar("memoria.py", "ler", cwd=tmp_path, env=env).stdout
    assert out.index("## org") < out.index("## time") < out.index("## projeto")
    assert "[obrigatório] nunca logar CPF" in out and "Precedência" in out
    time_md = (tmp_path / ".sentinela" / "time.md").read_text()
    assert time_md.count("## Testes") == 1 and "factory_boy" in time_md and "fixtures por arquivo" in time_md
    assert rodar("memoria.py", "adicionar", "chefe", "x", cwd=tmp_path, env=env).returncode == 2
    assert rodar("memoria.py", "adicionar", "projeto", "a" * 301, cwd=tmp_path, env=env).returncode == 2


# ------------------------------------------------------------ codekb
def git_repo(base, arquivos):
    for nome, texto in arquivos.items():
        p = base / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto)
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
        subprocess.run(["git", *cmd], cwd=base, check=True, capture_output=True)


def test_codekb_gera_e_detecta_deriva(tmp_path):
    git_repo(tmp_path, {
        "app/api/routes.py": "from app.application import casos\n@router.get('/x')\ndef f(): ...\n",
        "app/application/casos.py": "from ..domain import camera\n",
        "app/domain/camera.py": "class Camera: ...\n",
        "tests/test_x.py": "from app.api import routes\n",
        "pyproject.toml": 'dependencies = ["fastapi", "sqlalchemy"]\n',
    })
    assert rodar("codekb.py", "status", cwd=tmp_path).returncode == 2
    r = rodar("codekb.py", "gerar", cwd=tmp_path)
    assert r.returncode == 0 and "3 módulos, 2 dependências, 1 rotas" in r.stdout
    inv = (tmp_path / ".sentinela" / "codekb" / "inventario.md").read_text()
    assert "fastapi" in inv and "GET /x" in inv and "app/api --> " not in inv and "-->" in inv
    assert rodar("codekb.py", "status", cwd=tmp_path).returncode == 0
    (tmp_path / "app/domain/camera.py").write_text("from app.api import routes\nclass Camera: ...\n")
    r = rodar("codekb.py", "status", cwd=tmp_path)
    assert r.returncode == 1 and "DERIVA" in r.stdout and "app/domain -> app/api" in r.stdout


# ------------------------------------------------------------ ponte AI-DLC
def test_ponte_aidlc(tmp_path):
    assert rodar("ponte-aidlc.py", "detectar", cwd=tmp_path).returncode == 1
    intent = tmp_path / "aidlc" / "spaces" / "default" / "intents" / "todo"
    req = intent / "inception" / "requirements-analysis"
    req.mkdir(parents=True)
    (intent.parent / "active-intent").write_text("todo\n")
    (req / "requirements.md").write_text("## Functional Requirements\n### FR-1: CRUD\n### FR-2: Interface\n"
                                         "## Non-Functional Requirements\n- NFR1: render < 100ms\n")
    (req / "requirements-analysis-questions.md").write_text("### FR-9: não é requisito\n")
    (req / "traceability.json").write_text(json.dumps({"coverage": [
        {"id": "FR1", "status": "OK", "target": "US1.1"}, {"id": "FR2", "status": "GAP", "target": ""},
        {"id": "NFR1", "status": "Deferred", "target": "fase 2"}]}))
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text('def test_crud():\n    """FR-1"""\n')
    d = json.loads(rodar("ponte-aidlc.py", "detectar", "--json", cwd=tmp_path).stdout)
    assert d["intents"] == ["default/todo"] and d["ativo"].endswith("intents/todo")
    ids = [x["id"] for x in json.loads(rodar("ponte-aidlc.py", "requisitos", "--json", cwd=tmp_path).stdout)]
    assert ids == ["FR1", "FR2", "NFR1"]
    r = rodar("ponte-aidlc.py", "cobertura", "--json", cwd=tmp_path)
    c = json.loads(r.stdout)
    assert r.returncode == 1 and [f["id"] for f in c["falhas"]] == ["FR2"]
    assert c["sem_teste"] == ["FR2", "NFR1"] and c["adiados"][0]["id"] == "NFR1"
    assert not list((tmp_path / "aidlc").rglob("*.tmp"))  # só leitura


def test_migracao_exige_revisao_no_plano(estado, projeto):
    ate_etapa(estado, projeto, 2, perfil="migracao")
    estado("gate", "f", "ok", "--manual", "mecânica do teste")
    r = estado("pedir-aprovacao", "f", "plano")
    assert r.returncode == 1 and "revisão independente" in r.stdout
