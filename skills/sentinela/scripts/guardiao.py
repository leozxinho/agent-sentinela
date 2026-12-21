#!/usr/bin/env python3
"""Cão de guarda do sentinela: confere, fora do modelo, se a auditoria respeita as áreas escolhidas e o
formato do relatório. Determinístico e sem custo de API: não julga se um achado está certo (isso é do
revisor-independente), só se o combinado foi cumprido.

Uso:
  guardiao.py verificar <relatorio.md> [--papeis ids]   confere o relatório; 0 ok | 1 problemas | 2 uso inválido
  guardiao.py hook-skill      (PreToolUse em Skill/Read) bloqueia skill do sentinela fora das áreas escolhidas
  guardiao.py hook-escrita    (PreToolUse em Write/Edit) bloqueia escrever à mão em .sentinela/auditorias/: o
                              relatório e o .achados.json só saem do relatorio.py montar
  guardiao.py hook-fim        (SubagentStop) não deixa o agente sentinela encerrar sem relatório ou com
                              relatório incompleto, escrito à mão ou com .sentinela/auditoria.json inválido
                              (uma vez: na segunda tentativa, libera e registra)

Os hooks só agem com o sentinela ativo (.sentinela/ativo com menos de 12 h), fora do pipeline --dev (que tem
os gates do estado.py) e, no hook-skill, só quando .sentinela/papeis.json foi gravado nesta execução (mais novo
que .sentinela/ativo). Bloqueios e liberações vão para .sentinela/audit.jsonl. Desligar numa sessão:
SENTINELA_GUARDIAO=0. Qualquer erro de leitura nos hooks: saída 0 (o guardião nunca trava o trabalho por falha
própria).

Limite: escrita pelo Bash (cat >, tee) não passa pelo hook-escrita; o hook-fim pega o relatório sem
"gerado_por: relatorio.py" no cabeçalho.

Relatório (references/relatorio.md): gerado pelo relatorio.py (cabeçalho "gerado_por: relatorio.py");
seções 1, 2a, 2b, 3 e 5 (e 4 com a área Arquiteto); nota geral; cada
etapa das áreas citada no resumo executivo (executada ou pulada com motivo); linha "fora das áreas escolhidas" quando não são
todas; cada linha das tabelas de achados com evidência (2b: arquivo:linha; 2a: arquivo ou pasta).
"""
import importlib.util
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True  # importa papeis.py sem deixar __pycache__ na pasta do plugin
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _comum as comum  # noqa: E402
AQUI = Path(__file__).resolve().parent
SKILLS_DIR = AQUI.parent.parent
# Sempre permitidas durante a auditoria: o próprio sentinela, a contextualização, a revisão das propostas,
# o ADR oferecido no fim, a eficiência de tokens e a troca para o modo --dev.
SEMPRE = {"sentinela", "project-orchestrator", "revisor-independente", "registrar-decisao", "token-efficiency",
          "dev-pipeline"}
SECOES = [("1. Resumo executivo", r"resumo executivo"), ("2a. Arquitetura e engenharia", r"2a\.?\s*arquitetura"),
          ("2b. Código", r"2b\.?\s*codigo"), ("3. Vitórias rápidas", r"vitorias rapidas"),
          ("5. Conclusão", r"conclusao")]
EVID_ARQ_LINHA = re.compile(r"[\w./-]*[\w-]\.[A-Za-z]{1,6}:\d+|[\w./-]+/[\w.-]+:\d+")
EVID_ARQ = re.compile(r"[\w.-]+/[\w./-]*|[\w-]+\.[A-Za-z]{1,6}\b")
SEM_ACHADO = re.compile(r"nenhum|sem achados|nao ha", re.I)


def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def papeis_mod():
    spec = importlib.util.spec_from_file_location("papeis", AQUI / "papeis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def resolver(ids):
    """Etapas, skills e propostas das áreas; ids inválidos são ignorados; nenhum válido: None."""
    pm = papeis_mod()
    d = pm.carregar()
    validos = [i for i in ids if i in d["papeis"]]
    return pm.resolver(d, validos) if validos else None


def skills_do_sentinela():
    return {p.name for p in SKILLS_DIR.iterdir() if (p / "SKILL.md").is_file()}


# ------------------------------------------------------------------ estado do projeto
def achar_raiz(cwd):
    d = os.path.abspath(cwd)
    while True:
        if os.path.isdir(os.path.join(d, ".sentinela")):
            return d
        pai = os.path.dirname(d)
        if pai == d:
            return None
        d = pai


def hora_ativo(raiz):
    """Hora de criação de .sentinela/ativo se tiver menos de 12 h; senão None."""
    try:
        criado = int(re.sub(r"\D", "", open(os.path.join(raiz, ".sentinela", "ativo")).read()[:20]))
    except (OSError, ValueError):
        return None
    return criado if time.time() - criado < 43200 else None


def em_dev(raiz):
    """Pipeline --dev em andamento: os gates do estado.py governam, não o guardião."""
    try:
        with open(os.path.join(raiz, ".sentinela", "atual"), encoding="utf-8") as f:
            slug = f.read().strip()
        if not comum.slug_valido(slug):
            return False
        with open(os.path.join(raiz, ".sentinela", slug, "estado.json"), encoding="utf-8") as f:
            estado = json.load(f)
    except (OSError, ValueError):
        return False
    return estado.get("status") == "em_andamento"


def registrar(raiz, evento, detalhe):
    comum.registrar(os.path.join(raiz, ".sentinela"), evento, detalhe=detalhe)


def contexto_hook():
    """(dados do hook, raiz, hora do ativo) quando o guardião deve agir; senão None."""
    if os.environ.get("SENTINELA_GUARDIAO") == "0":
        return None
    try:
        d = json.load(sys.stdin)
    except Exception:
        return None
    raiz = achar_raiz(d.get("cwd") or os.getcwd())
    if not raiz:
        return None
    inicio = hora_ativo(raiz)
    if inicio is None or em_dev(raiz):
        return None
    return d, raiz, inicio


# ------------------------------------------------------------------ verificação do relatório
def papeis_do_cabecalho(texto):
    m = re.match(r"---\n(.*?)\n---", texto, re.S)
    p = re.search(r"^papeis:\s*\[([^\]]*)\]", m.group(1), re.M) if m else None
    return [x.strip().strip("'\"") for x in p.group(1).split(",") if x.strip()] if p else []


def secao(texto, inicio_rx):
    """Linhas da seção cujo título casa com inicio_rx, até o próximo título (#) ou a próxima subseção 2a/2b."""
    linhas = texto.splitlines()
    for i, li in enumerate(linhas):
        s = sem_acento(li).strip()
        if re.search(inicio_rx, s) and s.startswith(("#", "**")):
            for j in range(i + 1, len(linhas)):
                sj = sem_acento(linhas[j]).strip()
                if sj.startswith("#") or re.match(r"\**\s*2[ab]\.", sj):
                    return linhas[i + 1:j]
            return linhas[i + 1:]
    return None


def linhas_de_tabela(linhas):
    """Linhas de dados das tabelas markdown (sem cabeçalho, sem separador)."""
    out, cabecalho = [], True
    for li in linhas or []:
        s = li.strip()
        if not s.startswith("|"):
            cabecalho = True
            continue
        if re.fullmatch(r"\|[\s:|-]+", s):
            cabecalho = False
            continue
        if not cabecalho:
            out.append(s)
    return out


def verificar_texto(texto, ids=None):
    problemas = []
    if not re.match(r"---\n.*?^gerado_por:\s*relatorio\.py\s*$.*?\n---", texto, re.S | re.M):
        problemas.append("relatório escrito à mão: gere com 'relatorio.py montar .sentinela/auditoria.json' "
                         "(cabeçalho 'gerado_por: relatorio.py')")
    ids = ids or papeis_do_cabecalho(texto)
    res = resolver(ids) if ids else None
    plano = sem_acento(texto)
    for nome, rx in SECOES:
        if not re.search(rx, plano):
            problemas.append(f"falta a seção '{nome}'")
    if not re.search(r"nota geral\W{0,6}\d", plano):
        problemas.append("falta a nota geral (0 a 10) no resumo executivo")
    if res is None:
        problemas.append("áreas escolhidas desconhecidas: ponha 'papeis: [..]' no cabeçalho YAML (papeis.py)")
    else:
        if res["propostas_arquitetura"] and "melhorias de arquitetura" not in plano:
            problemas.append("falta a seção '4. Melhorias de arquitetura' (a área Arquiteto foi escolhida)")
        resumo = sem_acento("\n".join(secao(texto, r"resumo executivo") or []))
        # Etapas citadas por número: "Etapas executadas: 0, 9, 8" ou "puladas: 4 (sem API)".
        numeros = {int(n) for trecho in re.findall(r"etapas?[^:\n]*:([^\n.]*)", resumo)
                   for n in re.findall(r"(?<![\w.])(\d{1,2})(?![\w.])", trecho)}
        for e in res["etapas"]:
            if e["numero"] == 0:
                continue
            if sem_acento(e["nome"]) not in resumo and e["skill"] not in resumo and e["numero"] not in numeros:
                problemas.append(f"etapa {e['numero']} ({e['nome']}) não aparece no resumo executivo: diga se foi "
                                 "executada ou pulada, com o motivo")
        if not res["todos"] and "fora das areas" not in plano:
            problemas.append("falta a linha 'fora das áreas escolhidas' com as etapas não executadas")
    for nome, rx, evid, exemplo in (("2a", r"2a\.?\s*arquitetura", EVID_ARQ, "arquivos ou pastas"),
                                    ("2b", r"2b\.?\s*codigo", EVID_ARQ_LINHA, "arquivo:linha")):
        for linha in linhas_de_tabela(secao(texto, rx)):
            if evid.search(linha) or SEM_ACHADO.search(sem_acento(linha)):
                continue
            problemas.append(f"achado sem evidência ({exemplo}) em {nome}: {linha[:100]}")
    return problemas


def cmd_verificar(args):
    ids = []
    if "--papeis" in args:
        i = args.index("--papeis")
        if i + 1 >= len(args):
            print(__doc__)
            return 2
        ids = [x for x in re.split(r"[,\s]+", args[i + 1]) if x]
        args = args[:i] + args[i + 2:]
    if len(args) != 1 or not os.path.isfile(args[0]):
        print(__doc__)
        return 2
    problemas = verificar_texto(Path(args[0]).read_text(encoding="utf-8", errors="replace"), ids)
    for p in problemas:
        print(f"PROBLEMA: {p}")
    print("REPROVADO" if problemas else "APROVADO")
    return 1 if problemas else 0


# ------------------------------------------------------------------ hooks
def nome_da_skill(d):
    ferramenta, ti = d.get("tool_name") or "", d.get("tool_input") or {}
    if not isinstance(ti, dict):
        return None
    if ferramenta == "Skill":
        nome = str(ti.get("skill") or ti.get("command") or "").strip().lstrip("/")
        return nome.split(":")[-1].split()[0] if nome else None
    caminho = str(ti.get("file_path") or ti.get("path") or "")
    m = re.search(r"(?:^|/)skills/([\w-]+)/SKILL\.md$", caminho)
    return m.group(1) if m else None


def hook_skill():
    ctx = contexto_hook()
    if not ctx:
        return 0
    d, raiz, inicio = ctx
    nome = nome_da_skill(d)
    if not nome or nome in SEMPRE or nome not in skills_do_sentinela():
        return 0
    salvo = Path(raiz) / ".sentinela" / "papeis.json"
    try:
        if salvo.stat().st_mtime < inicio:  # seleção de outra execução: as áreas desta ainda não são conhecidas
            return 0
        ids = json.loads(salvo.read_text(encoding="utf-8")).get("papeis") or []
        res = resolver(ids)
    except (OSError, ValueError):
        return 0
    if not res or res["todos"] or nome in res["skills"]:
        return 0
    registrar(raiz, "guardiao_skill_bloqueada", f"{nome} fora das áreas {','.join(ids)}")
    print(f"BLOQUEADO pelo guardião do sentinela: a skill '{nome}' não pertence às áreas escolhidas "
          f"({', '.join(res['rotulos'])}). Etapa fora das áreas não é executada nem carregada: liste-a no relatório "
          "na linha 'fora das áreas escolhidas'. Se o usuário quiser essa área, grave a nova seleção com "
          "'papeis.py salvar' antes.", file=sys.stderr)
    return 2


def caminho_relatorio(d):
    ti = d.get("tool_input") or {}
    caminho = str(ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or "") if isinstance(ti, dict) else ""
    return caminho if re.search(r"(?:^|/)\.sentinela/auditorias/[^/]+\.(?:md|json)$", caminho) else None


def hook_escrita():
    ctx = contexto_hook()
    if not ctx:
        return 0
    d, raiz, _ = ctx
    caminho = caminho_relatorio(d)
    if not caminho:
        return 0
    registrar(raiz, "guardiao_escrita_bloqueada", caminho)
    print("BLOQUEADO pelo guardião do sentinela: o relatório e o .achados.json não são escritos à mão. Grave os "
          "dados em .sentinela/auditoria.json (exemplo: 'relatorio.py schema') e rode 'relatorio.py montar "
          ".sentinela/auditoria.json'; ele valida, calcula nota, contagens e evolução e grava os dois arquivos.",
          file=sys.stderr)
    return 2


def validar_dados(raiz):
    """Problemas do .sentinela/auditoria.json segundo o relatorio.py (fonte do relatório)."""
    arq = Path(raiz) / ".sentinela" / "auditoria.json"
    spec = importlib.util.spec_from_file_location("relatorio", AQUI / "relatorio.py")
    rel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rel)
    dados, erro = rel.carregar_json(arq)
    if erro:
        return [f".sentinela/auditoria.json: {erro}"]
    return [f".sentinela/auditoria.json: {p}" for p in rel.validar(dados)[0]]


def relatorio_desta_execucao(raiz, inicio):
    pasta = Path(raiz) / ".sentinela" / "auditorias"
    try:
        novos = [p for p in pasta.glob("*.md") if p.stat().st_mtime >= inicio]
    except OSError:
        return None
    return max(novos, key=lambda p: p.stat().st_mtime) if novos else None


def problemas_encerramento(raiz, inicio):
    """O que falta para a auditoria desta execução poder encerrar (lista vazia: pode)."""
    rel = relatorio_desta_execucao(raiz, inicio)
    if rel is None:
        return ["nenhum relatório salvo em .sentinela/auditorias/ nesta execução (references/relatorio.md, "
                "'Salvar e encerrar')"]
    return verificar_texto(rel.read_text(encoding="utf-8", errors="replace")) + validar_dados(raiz)


def hook_fim():
    ctx = contexto_hook()
    if not ctx:
        return 0
    d, raiz, inicio = ctx
    if "sentinela" not in str(d.get("agent_type") or ""):  # só o agente sentinela; sem o campo, não age
        return 0
    problemas = problemas_encerramento(raiz, inicio)
    if not problemas:
        return 0
    if d.get("stop_hook_active"):  # já bloqueado uma vez: libera para não prender o agente em laço
        registrar(raiz, "guardiao_encerrou_incompleto", "; ".join(problemas)[:500])
        return 0
    registrar(raiz, "guardiao_fim_bloqueado", f"{len(problemas)} problema(s)")
    print("O guardião do sentinela não deixou encerrar ainda:\n- " + "\n- ".join(problemas)
          + f"\nCorrija e, ao terminar, rode 'python3 {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'estado.py')}"
          " encerrar' (ele confere o relatório antes de desligar o sentinela).", file=sys.stderr)
    return 2


def main():
    args = sys.argv[1:]
    cmd = args[0] if args else ""
    if cmd == "verificar":
        return cmd_verificar(args[1:])
    hooks = {"hook-skill": hook_skill, "hook-escrita": hook_escrita, "hook-fim": hook_fim}
    if cmd in hooks:
        try:
            return hooks[cmd]()
        except Exception:  # noqa: BLE001 - falha do guardião nunca trava o trabalho
            return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
