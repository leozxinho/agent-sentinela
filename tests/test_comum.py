"""P1.2: uma regra só para achar a raiz, saber se o sentinela está ativo e gravar na trilha (scripts/_comum.py),
usada por todos os scripts Python e seguida pelo block-db.sh."""
import ast
import json
import time

import pytest
from conftest import SCRIPTS, comum, rodar, trilha
from test_block_db import payload


@pytest.fixture
def aninhado(projeto):
    """Projeto ativo com um subprojeto que tem .sentinela/ próprio e inativo: vale o mais próximo."""
    sub = projeto / "servicos" / "pagamentos"
    (sub / ".sentinela").mkdir(parents=True)
    return projeto, sub


def test_regra_da_raiz(aninhado, tmp_path):
    projeto, sub = aninhado
    c = comum()
    assert c.achar_sentinela(sub / "src") == str(sub)
    assert c.ativo(str(sub)) is None and c.ativo(str(projeto)) is not None
    (projeto / ".sentinela" / "ativo").write_text(f"{int(time.time()) - 50000}\n")
    assert c.ativo(str(projeto)) is None  # vencido (12 h)


def test_block_db_segue_o_sentinela_mais_proximo(aninhado):
    projeto, sub = aninhado
    assert rodar("block-db.sh", entrada=payload("psql", sub)).returncode == 0
    assert rodar("block-db.sh", entrada=payload("psql", projeto / "servicos")).returncode == 2


def test_guard_segue_o_sentinela_mais_proximo(aninhado, estado):
    projeto, sub = aninhado
    estado("init", "f")  # feature do projeto de fora, na etapa 1
    entrada = {"tool_name": "Write", "tool_input": {"file_path": str(sub / "a.py")}, "cwd": str(sub)}
    assert rodar("guard-escrita.py", entrada=entrada, cwd=sub).returncode == 0


def test_relatorio_de_subpasta_grava_na_raiz(projeto):
    sub = projeto / "app"
    sub.mkdir()
    dados = json.loads(rodar("relatorio.py", "schema").stdout)
    (projeto / ".sentinela" / "auditoria.json").write_text(json.dumps(dados))
    r = rodar("relatorio.py", "montar", str(projeto / ".sentinela" / "auditoria.json"), cwd=sub)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (sub / ".sentinela").exists()
    assert trilha(projeto)[-1]["evento"] == "auditoria"
    assert list((projeto / ".sentinela" / "auditorias").glob("*.md"))


def definicoes(arq):
    return {n.name for n in ast.walk(ast.parse(arq.read_text())) if isinstance(n, ast.FunctionDef)}


@pytest.mark.parametrize("arq", sorted(p for p in SCRIPTS.glob("*.py") if p.name != "_comum.py"), ids=lambda p: p.name)
def test_nenhum_script_reimplementa_o_comum(arq):
    repetidas = definicoes(arq) & {"achar_raiz", "achar_projeto", "achar_sentinela", "ativo", "hora_ativo",
                                   "slug_valido"}
    assert not repetidas, f"{arq.name} reimplementa {repetidas}: use _comum.py"
    texto = arq.read_text()
    assert '"audit.jsonl"), "a"' not in texto and "audit.jsonl\", \"a\"" not in texto, "grave a trilha por _comum"
