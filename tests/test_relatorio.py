"""relatorio.py: o relatório sai do JSON, com nota, contagens, "fora das áreas" e evolução calculadas."""
import json

from conftest import rodar, trilha


def exemplo():
    return json.loads(rodar("relatorio.py", "schema").stdout)


def montar(projeto, dados, data="2026-12-21T10:00"):
    arq = projeto / "auditoria.json"
    arq.write_text(json.dumps(dados, ensure_ascii=False))
    return rodar("relatorio.py", "montar", arq, "--data", data, cwd=projeto)


def test_schema_monta_relatorio_que_o_guardiao_aprova(projeto):
    r = montar(projeto, exemplo())
    assert r.returncode == 0, r.stdout
    md = projeto / ".sentinela" / "auditorias" / "2026-12-21-1000.md"
    texto = md.read_text()
    assert "nota_geral: 7\n" in texto and "achados: {critical: 0, high: 1, medium: 1, low: 0" in texto
    assert "**Fora das áreas escolhidas:** 3 Segurança" in texto and "5 Qualidade dos testes (sem suíte" in texto
    assert "Primeira auditoria" in texto
    v = rodar("guardiao.py", "verificar", md)
    assert v.returncode == 0, v.stdout
    achados = json.loads(md.with_suffix(".achados.json").read_text())
    assert [a["id"] for a in achados] == ["qa-012", "bugs-extra"] and achados[1]["linha"] == 42
    assert trilha(projeto)[-1]["evento"] == "auditoria" and "nota=7" in trilha(projeto)[-1]["detalhe"]
    assert rodar("sarif.py", md.with_suffix(".achados.json"), cwd=projeto).returncode == 0


def test_validacao_recusa_e_nao_grava(projeto):
    d = exemplo()
    d["etapas"] = [e for e in d["etapas"] if e["numero"] != 2] + [{"numero": 9, "status": "executada"}]
    d["achados"][1]["evidencia"] = ["app/api/routes.py"]
    d["notas"]["seguranca"] = {"nota": 5, "motivo": "x"}
    d["visao_estrutural"] = ["só uma"]
    r = montar(projeto, d)
    assert r.returncode == 1
    for esperado in ("etapa 2 (Bugs)", "etapa 9 foi executada, mas está fora", "precisa de evidência arquivo:linha",
                     "nota de 'seguranca', mas a etapa", "nota de 'bugs', mas a etapa", "3 a 5 linhas"):
        assert esperado in r.stdout, esperado
    assert not (projeto / ".sentinela" / "auditorias").exists()
    assert rodar("relatorio.py", "validar", projeto / "auditoria.json", cwd=projeto).returncode == 1
    assert rodar("relatorio.py", "montar").returncode == 2
    d = exemplo()
    del d["notas"]["api"]
    assert "falta a nota da área executada 'api'" in montar(projeto, d).stdout


def test_nota_ponderada_critical_e_low_excedentes(projeto):
    d = exemplo()
    d["etapas"][-1] = {"numero": 5, "status": "executada"}
    d["notas"]["testes"] = {"nota": 9, "motivo": "boa suíte"}  # peso 2: (8+6+7+18)/5 = 7.8
    assert "nota_geral: 7.8\n" in (montar(projeto, d) and next(
        (projeto / ".sentinela" / "auditorias").glob("*.md")).read_text())
    base = {"nivel": "codigo", "area": "bugs", "impacto": "i", "correcao": "c", "evidencia": ["a.py:1"]}
    d["achados"] += [dict(base, id="bugs-001", sev="CRITICAL", problema="RCE")] + \
        [dict(base, id=f"bugs-1{i:02d}", sev="LOW", problema=f"low {i}") for i in range(7)]
    texto = (projeto / ".sentinela" / "auditorias" / montar(projeto, d, "2026-12-21T11:00").stdout.split(
        "auditorias/")[1].split()[0]).read_text()
    assert "nota_geral: 6\n" in texto and "limitada a 6" in texto
    assert "**Corrigir já:** RCE (a.py:1)" in texto
    assert "low 4" in texto and "low 5" not in texto and "Outros 2 LOW de código: Bugs 2" in texto


def test_evolucao_contra_a_anterior_do_mesmo_modo(projeto):
    d = exemplo()
    assert montar(projeto, d, "2026-12-20T10:00").returncode == 0
    d["achados"] = d["achados"][1:]  # qa-012 resolvido
    d["notas"]["bugs"]["nota"] = 9
    r = montar(projeto, d, "2026-12-21T10:00")
    texto = (projeto / ".sentinela" / "auditorias" / "2026-12-21-1000.md").read_text()
    assert r.returncode == 0 and "Nota 7 → 8 (+1.0) · HIGH 1 → 0" in texto
    assert "Resolvidos: qa-012 · Recorrentes: bugs-extra" in texto
    d["papeis"] = ["qa", "engenheiro"]
    d["etapas"] += [{"numero": n, "status": "pulada", "motivo": "sem escopo"} for n in (3, 8)]
    r = montar(projeto, d, "2026-12-22T10:00")
    assert r.returncode == 0, r.stdout
    assert "nota geral não comparável" in (projeto / ".sentinela" / "auditorias" / "2026-12-22-1000.md").read_text()


def test_arquiteto_exige_recomendacao_e_gera_secao_4(projeto):
    d = exemplo()
    d["papeis"] = ["arquiteto"]
    d["etapas"] = [{"numero": 0, "status": "executada"}, {"numero": 4, "status": "executada"},
                   {"numero": 8, "status": "pulada", "motivo": "x"}, {"numero": 9, "status": "executada"}]
    d["notas"] = {"api": {"nota": 7, "motivo": "a"}, "arquitetura": {"nota": 5, "motivo": "b"}}
    d["achados"] = d["achados"][:1]
    r = montar(projeto, d)
    assert r.returncode == 1 and "'recomendacao' obrigatória" in r.stdout
    d["propostas"] = [{"titulo": "Casos de uso", "problema": "p", "proposta": "q", "beneficio": "b", "custo": "c",
                       "esforco": "médio"}]
    d["recomendacao"] = "Fazer a proposta 1 primeiro."
    assert montar(projeto, d).returncode == 0
    md = next((projeto / ".sentinela" / "auditorias").glob("*.md"))
    texto = md.read_text()
    assert "## 4. Melhorias de arquitetura para decisão do usuário" in texto and "Proposta 1: Casos de uso" in texto
    assert rodar("guardiao.py", "verificar", md).returncode == 0
