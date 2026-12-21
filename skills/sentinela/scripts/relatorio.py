#!/usr/bin/env python3
"""Relatório da auditoria gerado a partir de dados: o agente grava um JSON, o script valida e escreve o markdown.

Uso (na raiz do projeto):
  relatorio.py schema                         exemplo do JSON de entrada (válido; ponto de partida do agente)
  relatorio.py validar <auditoria.json>       só valida; 0 ok | 1 problemas | 2 uso inválido
  relatorio.py montar <auditoria.json> [--dir .sentinela/auditorias] [--data AAAA-MM-DDTHH:MM]
      valida e grava <dir>/AAAA-MM-DD-HHMM.md (formato de references/relatorio.md, cabeçalho de regras-comuns)
      e <dir>/AAAA-MM-DD-HHMM.achados.json (entrada do sarif.py), registra o evento "auditoria" em
      .sentinela/audit.jsonl e imprime o caminho. 0 ok | 1 JSON inválido (nada é gravado) | 2 uso inválido

Calculado pelo script, nunca pelo modelo: nota geral (média das áreas executadas, com peso 2 em Arquitetura,
Simplicidade, Testes e Observabilidade; CRITICAL aberto limita a 6), contagens por criticidade e nível, etapas
"fora das áreas escolhidas" (papeis.py), ordem dos achados, limite de 5 LOW de código listados, "Corrigir já",
evolução contra o relatório anterior do mesmo modo (nota, HIGH, ids resolvidos e recorrentes) e o .achados.json.
"""
import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True  # importa papeis.py sem deixar __pycache__ na pasta do plugin
AQUI = Path(__file__).resolve().parent
SEVS = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
NIVEIS = ["arquitetura", "engenharia", "codigo"]
AREAS = ["regressao", "bugs", "seguranca", "api", "testes", "performance", "observabilidade", "simplicidade",
         "arquitetura", "frontend", "seo", "ux", "devops"]
ROTULO_AREA = {"regressao": "Regressão", "bugs": "Bugs", "seguranca": "Segurança", "api": "API", "testes": "Testes",
               "performance": "Performance", "observabilidade": "Observabilidade", "simplicidade": "Simplicidade",
               "arquitetura": "Arquitetura", "frontend": "Frontend", "seo": "SEO", "ux": "UX", "devops": "DevOps"}
PESO_DOBRADO = {"arquitetura", "simplicidade", "testes", "observabilidade"}
COM_LINHA = re.compile(r":\d+")

EXEMPLO = {
    "projeto": "api-cameras",
    "stack": "Python 3.12, FastAPI, SQLAlchemy",
    "modo": "completo",
    "base": None,
    "papeis": ["qa"],
    "visao_estrutural": [
        "Camadas api -> application -> domain, mas rotas acessam o banco direto em 3 pontos.",
        "Contrato OpenAPI existe e diverge das rotas em 2 endpoints.",
        "Estado só no Postgres; worker de relatório é ponto único de falha.",
    ],
    "etapas": [
        {"numero": 0, "status": "executada"},
        {"numero": 1, "status": "executada"},
        {"numero": 2, "status": "executada"},
        {"numero": 4, "status": "executada"},
        {"numero": 5, "status": "pulada", "motivo": "sem suíte de testes no projeto"},
    ],
    "notas": {
        "regressao": {"nota": 8, "motivo": "mudanças recentes cobertas por teste"},
        "bugs": {"nota": 6, "motivo": "None sem checagem em rota pública"},
        "api": {"nota": 7, "motivo": "contrato diverge em 2 rotas"},
    },
    "achados": [
        {"id": "qa-012", "sev": "HIGH", "nivel": "arquitetura", "area": "api",
         "problema": "Rotas acessam o banco sem passar pela camada de aplicação",
         "evidencia": ["app/api/routes.py:30", "app/api/routes.py:55", "app/api/admin.py:12"],
         "impacto": "regra de negócio duplicada e sem teste", "correcao": "mover para casos de uso",
         "como_provar": "check-imports.sh sem violação"},
        {"id": "bugs-extra", "sev": "MEDIUM", "nivel": "codigo", "area": "bugs", "confirmado": True,
         "problema": "camera pode ser None e vira 500", "evidencia": ["app/api/routes.py:42"],
         "impacto": "erro 500 em id inexistente", "correcao": "devolver 404", "teste": "GET /cameras/999 -> 404"},
    ],
    "vitorias_rapidas": ["Devolver 404 em GET /cameras/{id} inexistente (app/api/routes.py:42)."],
    "propostas": [],
    "recomendacao": None,
    "linhas_area": ["qa: 50 verificações · 18 aplicáveis · 2 com achado · 32 não aplicáveis"],
    "aceitos": {"quantidade": 0, "vencidos": []},
    "descartados": 3,
    "conclusao": {
        "validado": ["pytest (12 testes, verdes)", "varrer.py --papeis qa"],
        "nao_validado": ["consultas reais ao banco (exige banco)"],
        "riscos": ["worker de relatório sem retry"],
        "eficiencia": "4 etapas executadas, 1 pulada; ~40 arquivos lidos; 1 execução da suíte; sem medição de tokens",
    },
}


def papeis_mod():
    spec = importlib.util.spec_from_file_location("papeis", AQUI / "papeis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def resolver(ids):
    pm = papeis_mod()
    d = pm.carregar()
    validos = [i for i in ids if i in d["papeis"]]
    return (pm.resolver(d, validos) if validos and len(validos) == len(ids) else None), d


def texto(v):
    return str(v or "").strip()


def evidencias(a):
    out = []
    for e in a.get("evidencia") or []:
        if isinstance(e, dict):
            arq = texto(e.get("arquivo"))
            out.append(f"{arq}:{e['linha']}" if arq and e.get("linha") else arq)
        else:
            out.append(texto(e))
    return [e for e in out if e]


# ------------------------------------------------------------------ validação
def validar(dados):
    """(problemas, contexto) — contexto traz o resolvido das áreas para o montar."""
    p = []
    if not isinstance(dados, dict):
        return ["o JSON precisa ser um objeto"], None
    for campo in ("projeto", "stack"):
        if not texto(dados.get(campo)):
            p.append(f"'{campo}' vazio")
    modo = dados.get("modo")
    if modo not in ("completo", "diff"):
        p.append("'modo' deve ser 'completo' ou 'diff'")
    if modo == "diff" and not texto(dados.get("base")):
        p.append("modo diff exige 'base'")
    ids = dados.get("papeis") or []
    res, cat = resolver(ids) if isinstance(ids, list) and ids else (None, None)
    if res is None:
        p.append("'papeis' vazio ou com área desconhecida (use os ids de papeis.py: "
                 "engenheiro, arquiteto, backend, frontend, uiux, qa, devops)")
    visao = dados.get("visao_estrutural") or []
    if not (3 <= len(visao) <= 5):
        p.append("'visao_estrutural' precisa de 3 a 5 linhas")

    etapas = {}
    for e in dados.get("etapas") or []:
        n = e.get("numero") if isinstance(e, dict) else None
        if not isinstance(n, int) or e.get("status") not in ("executada", "pulada"):
            p.append(f"etapa inválida: {e!r} (numero inteiro e status executada|pulada)")
            continue
        if e["status"] == "pulada" and not texto(e.get("motivo")):
            p.append(f"etapa {n} pulada sem 'motivo'")
        etapas[n] = e
    executadas_areas = set()
    if res:
        das_areas = {e["numero"]: e for e in res["etapas"]}
        for n, info in das_areas.items():
            if n not in etapas:
                p.append(f"etapa {n} ({info['nome']}) das áreas escolhidas sem status: executada ou pulada (com motivo)")
            elif etapas[n]["status"] == "executada" and info["area"]:
                executadas_areas.add(info["area"])
        for n, e in etapas.items():
            if n not in das_areas and e["status"] == "executada":
                p.append(f"etapa {n} foi executada, mas está fora das áreas escolhidas (não deve ser executada)")

    notas = dados.get("notas") or {}
    for area, v in notas.items():
        if area not in AREAS:
            p.append(f"nota de área desconhecida: '{area}'")
        elif not isinstance(v, dict) or not isinstance(v.get("nota"), (int, float)) or not 0 <= v["nota"] <= 10 \
                or not texto(v.get("motivo")):
            p.append(f"nota de '{area}' precisa de 'nota' (0 a 10) e 'motivo'")
        elif area not in executadas_areas and res:
            p.append(f"nota de '{area}', mas a etapa dessa área não foi executada")
    for area in sorted(executadas_areas - set(notas)):
        p.append(f"falta a nota da área executada '{area}'")

    for i, a in enumerate(dados.get("achados") or [], 1):
        nome = f"achado {i} ({texto(a.get('id')) or 'sem id'})" if isinstance(a, dict) else f"achado {i}"
        if not isinstance(a, dict):
            p.append(f"{nome}: precisa ser um objeto")
            continue
        if not texto(a.get("id")):
            p.append(f"{nome}: falta 'id' (id do catálogo ou <área>-extra)")
        if a.get("sev") not in SEVS:
            p.append(f"{nome}: 'sev' deve ser {', '.join(SEVS)}")
        if a.get("nivel") not in NIVEIS:
            p.append(f"{nome}: 'nivel' deve ser {', '.join(NIVEIS)}")
        if a.get("area") not in AREAS:
            p.append(f"{nome}: 'area' desconhecida ({a.get('area')!r})")
        for campo in ("problema", "impacto", "correcao"):
            if not texto(a.get(campo)):
                p.append(f"{nome}: '{campo}' vazio")
        ev = evidencias(a)
        if not ev:
            p.append(f"{nome}: sem 'evidencia' (arquivos, pastas ou arquivo:linha)")
        elif a.get("nivel") == "codigo" and not any(COM_LINHA.search(x) for x in ev):
            p.append(f"{nome}: achado de código precisa de evidência arquivo:linha")
    vit = dados.get("vitorias_rapidas") or []
    if len(vit) > 5:
        p.append("'vitorias_rapidas': no máximo 5")
    props = dados.get("propostas") or []
    if res and not res["propostas_arquitetura"] and props:
        p.append("'propostas' só com a área Arquiteto")
    if len(props) > 2:
        p.append("'propostas': no máximo 2")
    for i, pr in enumerate(props, 1):
        for campo in ("titulo", "problema", "proposta", "beneficio", "custo", "esforco"):
            if not texto((pr or {}).get(campo)):
                p.append(f"proposta {i}: '{campo}' vazio")
    if res and res["propostas_arquitetura"] and not texto(dados.get("recomendacao")):
        p.append("'recomendacao' obrigatória com a área Arquiteto (qual proposta primeiro, ou nenhuma, e por quê)")
    concl = dados.get("conclusao") or {}
    for campo in ("validado", "nao_validado", "riscos"):
        if not isinstance(concl.get(campo), list):
            p.append(f"'conclusao.{campo}' precisa ser lista (vazia se não houver)")
    if not texto(concl.get("eficiencia")):
        p.append("'conclusao.eficiencia' vazio (etapas, arquivos lidos, execuções da suíte; sem inventar tokens)")
    return p, {"res": res, "cat": cat, "etapas": etapas, "executadas_areas": executadas_areas}


# ------------------------------------------------------------------ cálculos
def nota_geral(notas, achados):
    soma = peso = 0
    for area, v in notas.items():
        w = 2 if area in PESO_DOBRADO else 1
        soma += v["nota"] * w
        peso += w
    if not peso:
        return None, False
    nota = round(soma / peso, 1)
    limitada = any(a["sev"] == "CRITICAL" for a in achados) and nota > 6
    return (6.0 if limitada else nota), limitada


def ler_cabecalho(caminho):
    try:
        t = Path(caminho).read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.match(r"---\n(.*?)\n---", t, re.S)
    if not m:
        return None
    h = {}
    for linha in m.group(1).splitlines():
        if ":" in linha:
            k, v = linha.split(":", 1)
            h[k.strip()] = v.split("#", 1)[0].strip()
    return h


def mapa_yaml(v):
    """'{a: 1, b: null}' -> {'a': '1', 'b': 'null'} (formato que este script grava)."""
    return {k.strip(): x.strip() for k, x in (par.split(":", 1) for par in v.strip("{} ").split(",") if ":" in par)}


def evolucao(pasta, atual_nome, modo, papeis, nota, high, notas, ids):
    anteriores = sorted(p for p in Path(pasta).glob("*.md") if p.name < atual_nome)
    for p in reversed(anteriores):
        h = ler_cabecalho(p)
        if not h or h.get("modo") != modo:
            continue
        linhas = []
        mesmos_papeis = sorted(re.findall(r"[\w-]+", h.get("papeis", ""))) == sorted(papeis)
        try:
            nota_ant = float(h.get("nota_geral"))
        except (TypeError, ValueError):
            nota_ant = None
        high_ant = mapa_yaml(h.get("achados", "")).get("high")
        if mesmos_papeis and nota_ant is not None and nota is not None:
            linhas.append(f"Nota {nota_ant:g} → {nota:g} ({nota - nota_ant:+.1f}) · HIGH {high_ant} → {high}"
                          f" (desde {p.stem})")
        else:
            ant = mapa_yaml(h.get("notas", ""))
            comuns = [f"{ROTULO_AREA[a]} {ant[a]} → {notas[a]['nota']:g}" for a in notas
                      if ant.get(a) not in (None, "null")]
            linhas.append("Áreas diferentes da auditoria anterior: nota geral não comparável"
                          + (f"; áreas em comum: {', '.join(comuns)}" if comuns else "") + f" (desde {p.stem})")
        try:
            ids_ant = {a["id"] for a in json.loads(p.with_suffix(".achados.json").read_text(encoding="utf-8"))}
        except (OSError, ValueError, KeyError, TypeError):
            ids_ant = None
        if ids_ant is not None:
            resolvidos, recorrentes = sorted(ids_ant - ids), sorted(ids_ant & ids)
            linhas.append(f"Resolvidos: {', '.join(resolvidos[:5]) or 'nenhum'}"
                          + (" ..." if len(resolvidos) > 5 else "")
                          + f" · Recorrentes: {', '.join(recorrentes[:5]) or 'nenhum'}"
                          + (" ..." if len(recorrentes) > 5 else ""))
        return linhas
    return ["Primeira auditoria deste modo."]


def commit():
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10,
                           check=False)
        return r.stdout.strip() or None
    except OSError:
        return None


# ------------------------------------------------------------------ markdown
def celula(v):
    return texto(v).replace("\n", " ").replace("|", "\\|") or "-"


def ordenar(achados):
    return sorted(achados, key=lambda a: (SEVS.index(a["sev"]), NIVEIS.index(a["nivel"])))


def montar_md(dados, ctx, data, commit_, evol):
    res, cat = ctx["res"], ctx["cat"]
    achados = ordenar(dados.get("achados") or [])
    notas = dados.get("notas") or {}
    nota, limitada = nota_geral(notas, achados)
    cont = {s: sum(a["sev"] == s for a in achados) for s in SEVS}
    niv = {n: sum(a["nivel"] == n for a in achados) for n in NIVEIS}
    aceitos = dados.get("aceitos") or {}
    das_areas = {e["numero"] for e in res["etapas"]}
    fora = [f"{n} {cat['etapas'][str(n)]['nome']}" for n in sorted(int(k) for k in cat["etapas"]) if n not in das_areas]
    nome_etapa = {e["numero"]: e["nome"] for e in res["etapas"]}
    executadas = [f"{n} {nome_etapa[n]}" for n, e in sorted(ctx["etapas"].items())
                  if e["status"] == "executada" and n in nome_etapa]
    puladas = [f"{n} {nome_etapa[n]} ({texto(e['motivo'])})" for n, e in sorted(ctx["etapas"].items())
               if e["status"] == "pulada" and n in nome_etapa]
    notas_yaml = ", ".join(f"{a}: {notas[a]['nota']:g}" if a in notas else f"{a}: null" for a in AREAS)

    L = ["---", f"data: {data}", f"modo: {dados['modo']}"]
    if dados["modo"] == "diff":
        L.append(f"base: {dados['base']}")
    L += [f"commit: {commit_ or 'desconhecido'}", f"papeis: [{', '.join(res['papeis'])}]",
          f"nota_geral: {'null' if nota is None else f'{nota:g}'}", f"notas: {{{notas_yaml}}}",
          f"achados: {{critical: {cont['CRITICAL']}, high: {cont['HIGH']}, medium: {cont['MEDIUM']}, "
          f"low: {cont['LOW']}, aceitos: {int(aceitos.get('quantidade') or 0)}, "
          f"descartados: {int(dados.get('descartados') or 0)}}}",
          f"niveis: {{arquitetura: {niv['arquitetura']}, engenharia: {niv['engenharia']}, codigo: {niv['codigo']}}}",
          "gerado_por: relatorio.py", "---",
          f"# Auditoria sentinela: {texto(dados['projeto'])}", "", "## 1. Resumo executivo",
          f"- **Projeto:** {texto(dados['projeto'])} · **Stack:** {texto(dados['stack'])} · **Modo:** "
          + (f"diff (base {dados['base']})" if dados["modo"] == "diff" else "completo"),
          f"- **Áreas escolhidas:** {', '.join(res['rotulos'])}",
          f"- **Etapas executadas:** {', '.join(executadas) or 'nenhuma'}",
          f"- **Etapas puladas:** {', '.join(puladas) or 'nenhuma'}",
          f"- **Fora das áreas escolhidas:** {', '.join(fora) or 'nenhuma (todas as áreas)'}",
          "- **Visão estrutural:**", *[f"  - {texto(v)}" for v in dados["visao_estrutural"]]]
    if nota is None:
        L.append("- **Nota geral:** sem nota (nenhuma área executada)")
    else:
        L.append(f"- **Nota geral: {nota:g}**" + (" (limitada a 6 por CRITICAL aberto)" if limitada else "")
                 + " · média das áreas executadas; Arquitetura, Simplicidade, Testes e Observabilidade pesam o dobro")
    L += [f"  - {ROTULO_AREA[a]}: {notas[a]['nota']:g} · {texto(notas[a]['motivo'])}" for a in AREAS if a in notas]
    L.append("- **Evolução:** " + " · ".join(evol))
    L.append(f"- **Achados:** CRITICAL {cont['CRITICAL']} · HIGH {cont['HIGH']} · MEDIUM {cont['MEDIUM']} · "
             f"LOW {cont['LOW']} · descartados na confirmação: {int(dados.get('descartados') or 0)}")
    vencidos = aceitos.get("vencidos") or []
    L.append(f"- **Aceitos (.sentinela/ignore.yml):** {int(aceitos.get('quantidade') or 0)}"
             + (f" · vencidos: {', '.join(map(texto, vencidos))}" if vencidos else ""))
    L += [f"- {texto(x)}" for x in dados.get("linhas_area") or []]

    L += ["", "## 2. Achados"]
    ja = [a for a in achados if a["sev"] == "CRITICAL" and a["nivel"] == "codigo"]
    if ja:
        L.append("**Corrigir já:** " + "; ".join(f"{texto(a['problema'])} ({evidencias(a)[0]})" for a in ja))
    L += ["", "### 2a. Arquitetura e engenharia", "",
          "| # | Criticidade | Nível | Área | Problema (causa) | Evidência (arquivos, ocorrências) | Impacto "
          "| Direção da correção | Como provar |", "|---|---|---|---|---|---|---|---|---|"]
    estrut = [a for a in achados if a["nivel"] != "codigo"]
    for i, a in enumerate(estrut, 1):
        L.append(f"| {i} | {a['sev']} | {a['nivel']} | {ROTULO_AREA[a['area']]} | {celula(a['problema'])} "
                 f"({a['id']}) | {celula(', '.join(evidencias(a)))} | {celula(a['impacto'])} | "
                 f"{celula(a['correcao'])} | {celula(a.get('como_provar'))} |")
    if not estrut:
        L.append("| - | Nenhum achado de arquitetura ou engenharia | | | | | | | |")
    codigo = [a for a in achados if a["nivel"] == "codigo"]
    low = [a for a in codigo if a["sev"] == "LOW"]
    listados = [a for a in codigo if a["sev"] != "LOW"] + low[:5]
    L += ["", "### 2b. Código", "",
          "| # | Criticidade | Área | Confirmado/Risco | Arquivo:linha / função | Problema | Impacto | Correção sugerida "
          "| Teste recomendado |", "|---|---|---|---|---|---|---|---|---|"]
    for i, a in enumerate(listados, 1):
        L.append(f"| {i} | {a['sev']} | {ROTULO_AREA[a['area']]} | "
                 f"{'Confirmado' if a.get('confirmado', True) else 'Risco'} | {celula(', '.join(evidencias(a)))} | "
                 f"{celula(a['problema'])} ({a['id']}) | {celula(a['impacto'])} | {celula(a['correcao'])} | "
                 f"{celula(a.get('teste'))} |")
    if not listados:
        L.append("| - | Nenhum achado de código | | | | | | | |")
    if len(low) > 5:
        resto = {}
        for a in low[5:]:
            resto[ROTULO_AREA[a["area"]]] = resto.get(ROTULO_AREA[a["area"]], 0) + 1
        L.append(f"\nOutros {len(low) - 5} LOW de código: " + ", ".join(f"{k} {v}" for k, v in resto.items()))

    L += ["", "## 3. Vitórias rápidas"]
    L += [f"{i}. {texto(v)}" for i, v in enumerate(dados.get("vitorias_rapidas") or [], 1)] or ["Nenhuma."]

    L += [""]
    if res["propostas_arquitetura"]:
        L.append("## 4. Melhorias de arquitetura para decisão do usuário")
        for i, pr in enumerate(dados.get("propostas") or [], 1):
            L += ["", f"### Proposta {i}: {texto(pr['titulo'])}", f"- **Problema atual:** {texto(pr['problema'])}",
                  f"- **Proposta:** {texto(pr['proposta'])}", f"- **Benefício:** {texto(pr['beneficio'])}",
                  f"- **Custo/risco:** {texto(pr['custo'])}", f"- **Esforço:** {texto(pr['esforco'])}"]
        if not dados.get("propostas"):
            L.append("Nenhuma proposta: a arquitetura atual é adequada ao problema.")
        L += ["", f"**Minha recomendação:** {texto(dados.get('recomendacao'))}"]
        if dados.get("propostas"):
            L.append("\nQual proposta você quer seguir? Nenhuma será implementada sem a sua resposta.")
    else:
        L.append("## 4. Melhorias de arquitetura\nAs propostas de arquitetura vêm com a área Arquiteto.")

    concl = dados["conclusao"]
    L += ["", "## 5. Conclusão",
          "- **Validado:** " + ("; ".join(map(texto, concl["validado"])) or "nada"),
          "- **Não validado:** " + ("; ".join(map(texto, concl["nao_validado"])) or "nada"),
          "- **Riscos restantes:** " + ("; ".join(map(texto, concl["riscos"])) or "nenhum identificado"),
          f"- **Eficiência:** {texto(concl['eficiencia'])}",
          "- **Próximos passos:** `/security-review` antes do commit e `/code-review` após correções.", ""]
    return "\n".join(L), nota, cont


def achados_json(dados):
    out = []
    for a in ordenar(dados.get("achados") or []):
        if a.get("confirmado") is False:
            continue
        ev = evidencias(a)[0]
        m = re.match(r"(.*?):(\d+)$", ev)
        out.append({"id": a["id"], "sev": a["sev"], "nivel": a["nivel"], "arquivo": m.group(1) if m else ev,
                    "linha": int(m.group(2)) if m else None, "mensagem": texto(a["problema"])})
    return out


# ------------------------------------------------------------------ comandos
def carregar_json(caminho):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8")), None
    except OSError as e:
        return None, f"não consegui ler {caminho}: {e}"
    except ValueError as e:
        return None, f"JSON inválido em {caminho}: {e}"


def cmd_montar(args, so_validar=False):
    opcoes = {"--dir": str(Path(".sentinela") / "auditorias"), "--data": None}
    resto = []
    i = 0
    while i < len(args):
        if args[i] in opcoes and i + 1 < len(args):
            opcoes[args[i]] = args[i + 1]
            i += 2
        else:
            resto.append(args[i])
            i += 1
    if len(resto) != 1:
        print(__doc__)
        return 2
    dados, erro = carregar_json(resto[0])
    if erro:
        print(f"ERRO: {erro}")
        return 1
    problemas, ctx = validar(dados)
    for p in problemas:
        print(f"PROBLEMA: {p}")
    if problemas:
        print("REPROVADO: nada foi gravado. Corrija o JSON e rode de novo.")
        return 1
    if so_validar:
        print("APROVADO")
        return 0
    try:
        quando = datetime.fromisoformat(opcoes["--data"]) if opcoes["--data"] else datetime.now()
    except ValueError:
        print("ERRO: --data no formato AAAA-MM-DDTHH:MM")
        return 2
    pasta = Path(opcoes["--dir"])
    pasta.mkdir(parents=True, exist_ok=True)
    base = quando.strftime("%Y-%m-%d-%H%M")
    nome, n = base, 2
    while (pasta / f"{nome}.md").exists():
        nome, n = f"{base}-{n}", n + 1
    achados = dados.get("achados") or []
    nota_prev, _ = nota_geral(dados.get("notas") or {}, achados)
    evol = evolucao(pasta, f"{nome}.md", dados["modo"], ctx["res"]["papeis"], nota_prev,
                    sum(a["sev"] == "HIGH" for a in achados), dados.get("notas") or {}, {a["id"] for a in achados})
    md, nota, _ = montar_md(dados, ctx, quando.strftime("%Y-%m-%dT%H:%M"), commit(), evol)
    (pasta / f"{nome}.achados.json").write_text(json.dumps(achados_json(dados), ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    (pasta / f"{nome}.md").write_text(md, encoding="utf-8")
    caminho = pasta / f"{nome}.md"
    trilha = Path(".sentinela") / "audit.jsonl"
    try:
        trilha.parent.mkdir(exist_ok=True)
        with open(trilha, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "evento": "auditoria",
                                "detalhe": f"{dados['modo']} nota={'null' if nota is None else f'{nota:g}'} "
                                           f"arquivo={caminho}", "commit": commit()}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    print(f"Relatório: {caminho}")
    print(f"Achados (SARIF: sarif.py): {pasta / f'{nome}.achados.json'}")
    print("APROVADO")
    return 0


def main():
    args = sys.argv[1:]
    cmd = args[0] if args else ""
    if cmd == "schema":
        print(json.dumps(EXEMPLO, ensure_ascii=False, indent=2))
        return 0
    if cmd == "validar":
        return cmd_montar(args[1:], so_validar=True)
    if cmd == "montar":
        return cmd_montar(args[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
