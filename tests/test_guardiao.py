"""Guardião do sentinela: skill fora das áreas, relatório incompleto e encerramento sem relatório."""
import json
import os
import time

from conftest import SCRIPTS, rodar, trilha

COMPLETO = """---
data: 2026-12-21T10:00
modo: completo
papeis: [qa]
nota_geral: 7.0
gerado_por: relatorio.py
---
# Auditoria

## 1. Resumo executivo
Áreas: QA. Nota geral: 7.0. Etapas: Regressões das mudanças recentes, Bugs, Rotas de API e Qualidade dos testes
executadas. Fora das áreas escolhidas: segurança, performance.

## 2. Achados
**2a. Arquitetura e engenharia**

| # | Criticidade | Nível | Área | Problema | Evidência | Impacto | Direção | Como provar |
|---|---|---|---|---|---|---|---|---|
| 1 | HIGH | arquitetura | testes | Sem teste de contrato | app/api/, tests/ | quebra | contrato | oasdiff |

**2b. Código**

| # | Criticidade | Área | Confirmado | Arquivo:linha | Problema | Impacto | Correção | Teste |
|---|---|---|---|---|---|---|---|---|
| 1 | MEDIUM | bugs | Confirmado | app/api/routes.py:42 | None sem checagem | 500 | checar | teste |

## 3. Vitórias rápidas
- checar None.

## 5. Conclusão
Validado com pytest.
"""


def guardiao(*args, entrada=None, cwd=None, env=None):
    return rodar("guardiao.py", *args, entrada=entrada, cwd=cwd, env=env)


def test_verificar_relatorio_completo_e_incompleto(tmp_path):
    rel = tmp_path / "r.md"
    rel.write_text(COMPLETO)
    r = guardiao("verificar", rel)
    assert r.returncode == 0 and "APROVADO" in r.stdout, r.stdout
    incompleto = (COMPLETO.replace("## 3. Vitórias rápidas", "## 3. Outros")
                  .replace("app/api/routes.py:42", "rotas").replace("Fora das áreas escolhidas", "Puladas")
                  .replace("Bugs, ", ""))
    rel.write_text(incompleto)
    r = guardiao("verificar", rel)
    assert r.returncode == 1
    for esperado in ("3. Vitórias rápidas", "sem evidência (arquivo:linha) em 2b", "fora das áreas", "(Bugs)"):
        assert esperado in r.stdout, esperado
    rel.write_text(COMPLETO)
    r = guardiao("verificar", rel, "--papeis", "arquiteto")  # Arquiteto exige a seção 4
    assert r.returncode == 1 and "Melhorias de arquitetura" in r.stdout
    assert guardiao("verificar").returncode == 2


def test_verificar_etapas_por_numero(tmp_path):
    rel = tmp_path / "r.md"
    rel.write_text(COMPLETO.replace("Etapas: Regressões das mudanças recentes, Bugs, Rotas de API e Qualidade dos testes\n"
                                    "executadas.", "Etapas executadas: 0, 1, 2, 5. Etapas puladas: 4 (sem API)."))
    assert guardiao("verificar", rel).returncode == 0
    rel.write_text(rel.read_text().replace("puladas: 4 (sem API)", "puladas: nenhuma"))
    r = guardiao("verificar", rel)
    assert r.returncode == 1 and "etapa 4 (Rotas de API)" in r.stdout


def test_verificar_tabela_sem_achados_passa(tmp_path):
    rel = tmp_path / "r.md"
    rel.write_text(COMPLETO.replace("| 1 | MEDIUM | bugs | Confirmado | app/api/routes.py:42 | None sem checagem "
                                    "| 500 | checar | teste |", "| - | Nenhum achado de código | | | | | | | |"))
    assert guardiao("verificar", rel).returncode == 0


def test_hook_skill_fora_das_areas(projeto):
    (projeto / ".sentinela" / "papeis.json").write_text(json.dumps({"papeis": ["qa"]}))
    entrada = {"cwd": str(projeto), "tool_name": "Skill", "tool_input": {"skill": "sentinela:seo"}}
    r = guardiao("hook-skill", entrada=entrada, cwd=projeto)
    assert r.returncode == 2 and "seo" in r.stderr
    assert trilha(projeto)[-1]["evento"] == "guardiao_skill_bloqueada"
    for skill in ("sentinela:bug-hunter", "project-orchestrator", "caveman:caveman"):  # da área, sempre, de fora
        entrada["tool_input"] = {"skill": skill}
        assert guardiao("hook-skill", entrada=entrada, cwd=projeto).returncode == 0, skill
    ler = {"cwd": str(projeto), "tool_name": "Read", "tool_input": {"file_path": str(SCRIPTS.parent.parent / "ux-auditor"
                                                                                       / "SKILL.md")}}
    assert guardiao("hook-skill", entrada=ler, cwd=projeto).returncode == 2
    entrada["tool_input"] = {"skill": "seo"}
    assert guardiao("hook-skill", entrada=entrada, cwd=projeto, env={"SENTINELA_GUARDIAO": "0"}).returncode == 0


def test_hook_skill_selecao_de_outra_execucao_nao_bloqueia(projeto):
    salvo = projeto / ".sentinela" / "papeis.json"
    salvo.write_text(json.dumps({"papeis": ["qa"]}))
    antigo = time.time() - 3600
    os.utime(salvo, (antigo, antigo))
    entrada = {"cwd": str(projeto), "tool_name": "Skill", "tool_input": {"skill": "seo"}}
    assert guardiao("hook-skill", entrada=entrada, cwd=projeto).returncode == 0
    (projeto / ".sentinela" / "ativo").unlink()  # sentinela inativo: nunca age
    salvo.write_text(json.dumps({"papeis": ["qa"]}))
    assert guardiao("hook-skill", entrada=entrada, cwd=projeto).returncode == 0


def test_verificar_exige_gerado_pelo_relatorio_py(tmp_path):
    rel = tmp_path / "r.md"
    rel.write_text(COMPLETO.replace("gerado_por: relatorio.py\n", ""))
    r = guardiao("verificar", rel)
    assert r.returncode == 1 and "escrito à mão" in r.stdout


def test_hook_escrita_bloqueia_relatorio_a_mao(projeto):
    aud = projeto / ".sentinela" / "auditorias"
    for alvo, bloqueia in ((aud / "2026-12-21-1000.md", True), (aud / "2026-12-21-1000.achados.json", True),
                           (projeto / ".sentinela" / "auditoria.json", False), (projeto / "app.py", False)):
        for ferramenta in ("Write", "Edit"):
            entrada = {"cwd": str(projeto), "tool_name": ferramenta, "tool_input": {"file_path": str(alvo)}}
            r = guardiao("hook-escrita", entrada=entrada, cwd=projeto)
            assert r.returncode == (2 if bloqueia else 0), (alvo, ferramenta)
    assert trilha(projeto)[-1]["evento"] == "guardiao_escrita_bloqueada"
    (projeto / ".sentinela" / "ativo").unlink()  # sentinela inativo: o time pode editar o histórico
    entrada = {"cwd": str(projeto), "tool_name": "Write", "tool_input": {"file_path": str(aud / "x.md")}}
    assert guardiao("hook-escrita", entrada=entrada, cwd=projeto).returncode == 0


def test_hook_fim(projeto):
    fim = {"cwd": str(projeto), "agent_type": "sentinela:sentinela", "stop_hook_active": False}
    r = guardiao("hook-fim", entrada=fim, cwd=projeto)
    assert r.returncode == 2 and "nenhum relatório" in r.stderr
    assert guardiao("hook-fim", entrada=dict(fim, agent_type="Explore"), cwd=projeto).returncode == 0
    assert guardiao("hook-fim", entrada={"cwd": str(projeto)}, cwd=projeto).returncode == 0  # sem agent_type
    aud = projeto / ".sentinela" / "auditorias"
    aud.mkdir()
    (aud / "2026-12-21-0900.md").write_text(COMPLETO.replace("gerado_por: relatorio.py\n", ""))  # à mão
    r = guardiao("hook-fim", entrada=fim, cwd=projeto)
    assert r.returncode == 2 and "escrito à mão" in r.stderr and "auditoria.json" in r.stderr
    r = guardiao("hook-fim", entrada=dict(fim, stop_hook_active=True), cwd=projeto)  # segunda vez: libera
    assert r.returncode == 0 and trilha(projeto)[-1]["evento"] == "guardiao_encerrou_incompleto"
    dados = json.loads(rodar("relatorio.py", "schema").stdout)
    (projeto / ".sentinela" / "auditoria.json").write_text(json.dumps(dados))
    time.sleep(0.01)
    assert rodar("relatorio.py", "montar", ".sentinela/auditoria.json", cwd=projeto).returncode == 0
    r = guardiao("hook-fim", entrada=fim, cwd=projeto)
    assert r.returncode == 0, r.stderr
    dados["papeis"] = ["inexistente"]  # dados mudaram depois do relatório e ficaram inválidos
    (projeto / ".sentinela" / "auditoria.json").write_text(json.dumps(dados))
    r = guardiao("hook-fim", entrada=fim, cwd=projeto)
    assert r.returncode == 2 and "'papeis' vazio ou com área desconhecida" in r.stderr


def test_hook_nao_age_no_dev(projeto):
    (projeto / ".sentinela" / "atual").write_text("feat")
    (projeto / ".sentinela" / "feat").mkdir()
    (projeto / ".sentinela" / "feat" / "estado.json").write_text(json.dumps({"status": "em_andamento"}))
    (projeto / ".sentinela" / "papeis.json").write_text(json.dumps({"papeis": ["qa"]}))
    entrada = {"cwd": str(projeto), "tool_name": "Skill", "tool_input": {"skill": "seo"}}
    assert guardiao("hook-skill", entrada=entrada, cwd=projeto).returncode == 0
