"""Regras de arquitetura (codekb.py regras), ADR verificado, gates de ameacas.md e migracao.md e validação
sem custo do fixture."""
import importlib.util
import subprocess
import sys

import pytest
from conftest import REPO, SCRIPTS, rodar


def repo_git(base, arquivos):
    for nome, texto in arquivos.items():
        p = base / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto)
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
        subprocess.run(["git", *cmd], cwd=base, check=True, capture_output=True)


CAMADAS = {
    "app/api/rotas.py": "from app.application import casos\n",
    "app/application/casos.py": "from app.domain import camera\n",
    "app/domain/camera.py": "class Camera: ...\n",
}


def regras(tmp_path, texto):
    (tmp_path / ".sentinela").mkdir(exist_ok=True)
    (tmp_path / ".sentinela" / "arquitetura.yml").write_text(texto)
    return rodar("codekb.py", "regras", cwd=tmp_path)


# ------------------------------------------------------------ codekb regras
def test_regras_sem_arquivo(tmp_path):
    repo_git(tmp_path, CAMADAS)
    assert rodar("codekb.py", "regras", cwd=tmp_path).returncode == 2


def test_regras_aprova_camadas_corretas(tmp_path):
    repo_git(tmp_path, CAMADAS)
    r = regras(tmp_path, "regras:\n  - modulo: app/domain\n    pode_depender_de: []\n"
                         "  - modulo: app/application\n    pode_depender_de: [app/domain]\n")
    assert r.returncode == 0 and "APROVADO" in r.stdout


def test_regras_reprova_dependencia_proibida_com_evidencia(tmp_path):
    arquivos = dict(CAMADAS, **{"app/domain/camera.py": "from app.api import rotas\nclass Camera: ...\n"})
    repo_git(tmp_path, arquivos)
    r = regras(tmp_path, "regras:\n  - modulo: app/domain\n    pode_depender_de: []\n    motivo: ADR-0002\n"
                         "  - modulo: 'app/a*'\n    nao_pode_depender_de: [app/api]\n")
    assert r.returncode == 1
    assert "VIOLAÇÃO: app/domain -> app/api em app/domain/camera.py; regra 1 (ADR-0002)" in r.stdout


def test_regras_avisa_modulo_inexistente_e_recusa_regra_incompleta(tmp_path):
    repo_git(tmp_path, CAMADAS)
    r = regras(tmp_path, "regras:\n  - modulo: app/nada\n    pode_depender_de: []\n")
    assert r.returncode == 0 and "AVISO" in r.stdout and "app/nada" in r.stdout
    assert regras(tmp_path, "regras:\n  - modulo: app/domain\n").returncode == 2
    assert regras(tmp_path, "regras: [\n").returncode == 2


def test_leitor_sem_pyyaml(monkeypatch):
    spec = importlib.util.spec_from_file_location("codekb", SCRIPTS / "codekb.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setitem(sys.modules, "yaml", None)  # import yaml -> ImportError
    lido = mod.ler_regras("regras:\n  # comentário\n  - modulo: app/domain\n    pode_depender_de: []  # fechado\n"
                          "    motivo: \"ADR-0002\"\n  - modulo: app/api\n    nao_pode_depender_de: [app/infra, 'x/*']\n")
    assert lido == [{"modulo": "app/domain", "pode_depender_de": [], "motivo": "ADR-0002"},
                    {"modulo": "app/api", "nao_pode_depender_de": ["app/infra", "x/*"]}]
    assert mod.ler_regras("isto não é yaml") is None


# ------------------------------------------------------------ adr verificar
def test_adr_verificar(tmp_path):
    rodar("adr.py", "novo", "Domínio sem framework", "--status", "aceito", cwd=tmp_path)
    r = rodar("adr.py", "verificar", cwd=tmp_path)
    assert r.returncode == 1 and "ADR-0001" in r.stdout and "vazio" in r.stdout
    regras(tmp_path, "regras:\n  - modulo: app/domain\n    pode_depender_de: []\n    motivo: ADR-0001\n")
    assert rodar("adr.py", "verificar", cwd=tmp_path).returncode == 0
    rodar("adr.py", "novo", "Paginação por cursor", "--status", "aceito", cwd=tmp_path)
    adr2 = next((tmp_path / "docs" / "adr").glob("0002-*.md"))
    adr2.write_text(adr2.read_text().replace("## Como verificar\n", "## Como verificar\n`tests/test_pag.py`\n"))
    r = rodar("adr.py", "verificar", cwd=tmp_path)
    assert r.returncode == 1 and "não existem: tests/test_pag.py" in r.stdout
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_pag.py").write_text("")
    assert rodar("adr.py", "verificar", cwd=tmp_path).returncode == 0
    rodar("adr.py", "novo", "Proposto sem verificação", cwd=tmp_path)  # proposto não conta
    assert rodar("adr.py", "verificar", cwd=tmp_path).returncode == 0


# ------------------------------------------------------------ check-ameacas
AMEACAS = """# Modelo de ameaças: câmeras
## Escopo e implantação
API multi-tenant.
## Diagrama de fluxo de dados
```mermaid
graph LR
  subgraph Internet
    U[Usuário]
  end
  U --> API
```
## Ameaças
| # | Elemento | STRIDE | Ameaça | Risco | Mitigação (onde) | Requisito/CA |
|---|---|---|---|---|---|---|
| 1 | API | E | outro tenant lê câmera | alto | filtro por tenant no caso de uso | R3, CA5 |
| 2 | API | D | listagem sem limite | médio | limite 100 | R2 |
| 3 | Log | I | token no log | alto | | |
## Risco residual e aceites
- Ameaça 3 aceita pelo usuário: logs ficam só no host local.
"""
SPEC = "## Requisitos\n- R2: limita\n- R3: isola tenant\n## Critérios de aceite\n- CA5 (R3): outro tenant recebe 404\n"


def ameacas(tmp_path, texto, spec=SPEC):
    pasta = tmp_path / ".sentinela" / "f"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "ameacas.md").write_text(texto)
    if spec is not None:
        (pasta / "spec.md").write_text(spec)
    return rodar("check-ameacas.py", ".sentinela/f", cwd=tmp_path)


def test_ameacas_aprovado(tmp_path):
    r = ameacas(tmp_path, AMEACAS)
    assert r.returncode == 0, r.stdout
    assert "risco alto: 2" in r.stdout


def test_ameacas_reprova(tmp_path):
    texto = (AMEACAS.replace("R3, CA5", "R9").replace("- Ameaça 3 aceita pelo usuário: logs ficam só no host local.", "")
             .replace("| D |", "| X |").replace("subgraph Internet", "").replace("  end\n", ""))
    texto = texto.replace("| 3 | Log", "| 4 | Fila | T | adulteração | alto | assinatura | |\n| 3 | Log")
    r = ameacas(tmp_path, texto)
    out = r.stdout
    assert r.returncode == 1
    for trecho in ("fronteira de confiança", "ameaça 1: cita R9", "ameaça 2: STRIDE 'X'",
                   "ameaça 3 (risco alto) sem mitigação", "ameaça 4 (risco alto): mitigação não virou requisito"):
        assert trecho in out, (trecho, out)


def test_ameacas_nao_aplicavel_e_ausente(tmp_path):
    assert ameacas(tmp_path, "Modelo de ameaças não aplicável: script local sem rede e sem dados de terceiros.",
                   spec=None).returncode == 0
    assert ameacas(tmp_path, "Modelo de ameaças não aplicável: x", spec=None).returncode == 1
    assert rodar("check-ameacas.py", ".sentinela/outra", cwd=tmp_path).returncode == 2


# ------------------------------------------------------------ check-migracao
MIGRACAO = """# Migração: separar nome em nome e sobrenome
## O que muda e quem usa
Coluna `nome` em `clientes`; lida pela API e pelo relatório; escrita só pela API.
## Janela de compatibilidade
Duas versões convivem por uma semana.
## Sequência
1. Expandir: criar colunas novas, código escreve nas duas.
2. Migrar: job idempotente copia os dados.
3. Verificar: contagem e amostra batem.
4. Contrair: remover `nome` (ver Contração).
## Volta (rollback)
Até o estágio 3, voltar a versão anterior; as colunas novas são ignoradas.
## Falha no meio
Job retoma pelo último id processado.
## Contração
Passo separado, só com pedido explícito do usuário, em outra execução.
## Verificação
Testes com fakes para leitura nos dois formatos; aplicação no banco: não validado (exige banco).
"""


def migracao(tmp_path, texto):
    pasta = tmp_path / ".sentinela" / "m"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "migracao.md").write_text(texto)
    return rodar("check-migracao.py", ".sentinela/m", cwd=tmp_path)


def test_migracao_aprovada(tmp_path):
    r = migracao(tmp_path, MIGRACAO)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("troca, esperado", [
    (("## Janela de compatibilidade\nDuas versões convivem por uma semana.\n", ""), "'Janela de compatibilidade' ausente"),
    (("Até o estágio 3, voltar a versão anterior; as colunas novas são ignoradas.", "Não há."), "sem caminho de volta"),
    (("Passo separado, só com pedido explícito do usuário, em outra execução.", "Remove a coluna no fim."),
     "Contração precisa ser passo separado"),
    (("3. Verificar: contagem e amostra batem.\n", ""), "sem os estágios: verificar"),
    (("1. Expandir", "1. Migrar antes; expandir"), "fora da ordem"),
    (("Job retoma", "O sentinela aplica a migração e o job retoma"), "não aplica migração"),
])
def test_migracao_reprova(tmp_path, troca, esperado):
    r = migracao(tmp_path, MIGRACAO.replace(*troca))
    assert r.returncode == 1 and esperado in r.stdout, r.stdout


def test_migracao_irreversivel_aceita(tmp_path):
    texto = MIGRACAO.replace("Até o estágio 3, voltar a versão anterior; as colunas novas são ignoradas.",
                             "Não há volta: irreversível, aceito pelo usuário em 2026-12-18.")
    assert migracao(tmp_path, texto).returncode == 0


# ------------------------------------------------------------ validação sem custo
def test_validar_fixture_detecta_tudo_que_e_de_script():
    r = subprocess.run([sys.executable, str(REPO / "evals" / "validar.py")], capture_output=True, text=True,
                       timeout=180, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FALTOU" not in r.stdout and "APROVADO" in r.stdout
