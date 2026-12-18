#!/usr/bin/env python3
"""Máquina de estados do pipeline --dev do sentinela, com trilha de auditoria.

O avanço entre etapas é decidido por este script, não pelo modelo: uma etapa só avança com o
gate aprovado e, nas etapas com aprovação, com uma resposta do usuário registrada DEPOIS do pedido.

Uso (na raiz do projeto):
  estado.py init <slug> [--perfil feature|express|bugfix|refactor] [--from N]
  estado.py status [slug]
  estado.py gate <slug> ok|falhou "<detalhe>"
  estado.py pedir-aprovacao <slug> "<o que o usuário deve aprovar>"
  estado.py aprovar <slug> "<resumo da resposta do usuário>" [--nao-verificada]
  estado.py pular <slug> <etapa> "<motivo>"        (só etapas condicionais)
  estado.py avancar <slug>
  estado.py bloquear <slug> "<motivo>"
  estado.py evento <tipo> "<detalhe>"               (registro livre na trilha)
  estado.py relatorio [slug]                        (resumo da trilha: gates, aprovações, bloqueios, duração)
  estado.py hook-turno                              (hook: marca resposta do usuário; lê o payload no stdin)

Arquivos: .sentinela/<slug>/estado.json, .sentinela/atual (feature em andamento),
.sentinela/turno-usuario (hora da última resposta do usuário), .sentinela/audit.jsonl (só acréscimo).
Saída: 0 ok | 1 recusado (motivo no stdout) | 2 uso inválido.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime

ETAPAS = {1: "diagnostico", 2: "desafio", 3: "contrato", 4: "modelagem", 5: "implementacao", 6: "validacao"}
COM_APROVACAO = {1, 2, 3}
CONDICIONAIS = {3}
PERFIS = {
    "feature": [1, 2, 3, 4, 5, 6],
    "express": [1, 4, 5, 6],
    "bugfix": [1, 4, 5, 6],
    "refactor": [1, 4, 5, 6],
}
MAX_TENTATIVAS = 3
RAIZ = ".sentinela"


def sair(msg, codigo=1):
    print(msg)
    sys.exit(codigo)


def commit():
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or None
    except Exception:
        return None


def auditar(evento, slug=None, etapa=None, detalhe=None, raiz=RAIZ):
    os.makedirs(raiz, exist_ok=True)
    linha = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "evento": evento, "slug": slug,
             "etapa": etapa, "detalhe": detalhe, "commit": commit()}
    with open(os.path.join(raiz, "audit.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({k: v for k, v in linha.items() if v is not None}, ensure_ascii=False) + "\n")


def caminho(slug):
    return os.path.join(RAIZ, slug, "estado.json")


def carregar(slug):
    try:
        with open(caminho(slug), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        sair(f"RECUSADO: feature '{slug}' não iniciada. Rode: estado.py init {slug}")


def salvar(e):
    os.makedirs(os.path.dirname(caminho(e["slug"])), exist_ok=True)
    tmp = caminho(e["slug"]) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(e, f, indent=2, ensure_ascii=False)
    os.replace(tmp, caminho(e["slug"]))


def etapa_atual(e):
    return e["etapas"][str(e["atual"])]


def exigir_andamento(e):
    if e["status"] != "em_andamento":
        sair(f"RECUSADO: feature '{e['slug']}' está {e['status'].upper()}.")


def mostrar(e):
    marca = {"aprovada": "✔", "pulada": "PULADA", "pendente": "·", "em_andamento": "▶"}
    partes = []
    for n in e["perfil_etapas"]:
        et = e["etapas"][str(n)]
        txt = f"{n} {marca.get(et['status'], et['status'])}"
        if et["status"] == "pulada":
            txt += f" ({et.get('motivo', '')})"
        partes.append(txt)
    print(f"Feature: {e['slug']}  Perfil: {e['perfil']}  Status: {e['status'].upper()}")
    print("Etapas: " + " | ".join(partes))
    if e["status"] == "em_andamento":
        et = etapa_atual(e)
        falta = []
        if et.get("gate") != "ok":
            falta.append(f"gate ({et.get('gate') or 'não avaliado'}, tentativas {et['tentativas']}/{MAX_TENTATIVAS})")
        if e["atual"] in COM_APROVACAO and not et.get("aprovado_em"):
            falta.append("aprovação do usuário" + (" (pedida)" if et.get("pedido_em") else ""))
        print(f"Atual: {e['atual']} {ETAPAS[e['atual']]}  Falta: {', '.join(falta) or 'nada (rode avancar)'}")


def cmd_init(args):
    if not args:
        sair(__doc__, 2)
    slug, perfil, desde = args[0], "feature", None
    resto = args[1:]
    while resto:
        op = resto.pop(0)
        if op.startswith("--perfil"):
            perfil = op.split("=", 1)[1] if "=" in op else (resto.pop(0) if resto else "")
        elif op.startswith("--from"):
            desde = op.split("=", 1)[1] if "=" in op else (resto.pop(0) if resto else "")
        else:
            sair(f"opção desconhecida: {op}", 2)
    if perfil not in PERFIS:
        sair(f"perfil inválido: {perfil}. Use: {', '.join(PERFIS)}", 2)

    if os.path.exists(caminho(slug)):
        if desde is None:
            sair(f"RECUSADO: '{slug}' já existe. Use status, ou init {slug} --from N para reabrir a partir da etapa N.")
        e = carregar(slug)
        n = int(desde)
        if n not in e["perfil_etapas"]:
            sair(f"RECUSADO: etapa {n} não faz parte do perfil {e['perfil']}.")
        for m in e["perfil_etapas"]:
            if m >= n:
                e["etapas"][str(m)] = {"status": "pendente", "tentativas": 0}
        e["etapas"][str(n)]["status"] = "em_andamento"
        e["atual"], e["status"] = n, "em_andamento"
        salvar(e)
        auditar("reaberta", slug, n, f"etapas >= {n} reabertas")
    else:
        etapas = PERFIS[perfil]
        e = {"slug": slug, "perfil": perfil, "perfil_etapas": etapas, "status": "em_andamento",
             "atual": etapas[0], "criado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
             "etapas": {str(n): {"status": "pendente", "tentativas": 0} for n in ETAPAS}}
        for n in ETAPAS:
            if n not in etapas:
                e["etapas"][str(n)] = {"status": "pulada", "motivo": f"perfil {perfil}", "tentativas": 0}
        e["etapas"][str(etapas[0])]["status"] = "em_andamento"
        salvar(e)
        auditar("iniciada", slug, etapas[0], f"perfil {perfil}")
    with open(os.path.join(RAIZ, "atual"), "w", encoding="utf-8") as f:
        f.write(slug + "\n")
    mostrar(e)


def cmd_status(args):
    slug = args[0] if args else None
    if not slug:
        try:
            slug = open(os.path.join(RAIZ, "atual"), encoding="utf-8").read().strip()
        except FileNotFoundError:
            sair("Nenhuma feature em andamento.", 0)
    mostrar(carregar(slug))


def cmd_gate(args):
    if len(args) < 2 or args[1] not in ("ok", "falhou"):
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    et, detalhe = etapa_atual(e), " ".join(args[2:]) or None
    if args[1] == "ok":
        et["gate"] = "ok"
        salvar(e)
        auditar("gate_ok", e["slug"], e["atual"], detalhe)
        print(f"Gate da etapa {e['atual']} APROVADO.")
        return
    et["gate"], et["tentativas"] = "falhou", et["tentativas"] + 1
    auditar("gate_falhou", e["slug"], e["atual"], detalhe)
    if et["tentativas"] >= MAX_TENTATIVAS:
        e["status"] = "bloqueada"
        salvar(e)
        auditar("bloqueada", e["slug"], e["atual"], f"{MAX_TENTATIVAS} falhas de gate")
        sair(f"BLOQUEADA na etapa {e['atual']}: {MAX_TENTATIVAS} falhas de gate. Pare e reporte ao usuário.")
    salvar(e)
    print(f"Gate da etapa {e['atual']} REPROVADO (tentativa {et['tentativas']}/{MAX_TENTATIVAS}). Corrija na mesma etapa.")


def cmd_pedir(args):
    if len(args) < 2:
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    if e["atual"] not in COM_APROVACAO:
        sair(f"RECUSADO: etapa {e['atual']} não tem aprovação do usuário.")
    et = etapa_atual(e)
    if et.get("gate") != "ok":
        sair("RECUSADO: aprove o gate da etapa antes de pedir aprovação ao usuário.")
    et["pedido_em"] = time.time()
    et.pop("aprovado_em", None)
    salvar(e)
    auditar("aprovacao_pedida", e["slug"], e["atual"], " ".join(args[1:]))
    print("Pedido registrado. Pergunte ao usuário e ESPERE a resposta antes de rodar aprovar.")


def ultimo_turno():
    try:
        return float(open(os.path.join(RAIZ, "turno-usuario"), encoding="utf-8").read().strip())
    except (FileNotFoundError, ValueError):
        return 0.0


def cmd_aprovar(args):
    if len(args) < 2:
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    et = etapa_atual(e)
    sem_hook = "--nao-verificada" in args
    resumo = " ".join(a for a in args[1:] if a != "--nao-verificada")
    if not et.get("pedido_em"):
        sair("RECUSADO: rode pedir-aprovacao antes.")
    if not sem_hook and ultimo_turno() <= et["pedido_em"]:
        sair("RECUSADO: não há resposta do usuário depois do pedido. Pergunte e espere a resposta.")
    et["aprovado_em"] = time.time()
    et["verificada"] = not sem_hook
    salvar(e)
    auditar("aprovacao_nao_verificada" if sem_hook else "aprovada_pelo_usuario", e["slug"], e["atual"], resumo)
    print(f"Aprovação da etapa {e['atual']} registrada.")


def cmd_pular(args):
    if len(args) < 3:
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    n = int(args[1])
    if n not in CONDICIONAIS:
        sair(f"RECUSADO: etapa {n} não é condicional. Para pular etapas, use outro perfil.")
    et = e["etapas"][str(n)]
    if et["status"] in ("aprovada", "pulada"):
        sair(f"RECUSADO: etapa {n} já está {et['status']}.")
    et.update(status="pulada", motivo=" ".join(args[2:]))
    if e["atual"] == n:
        proxima(e)
    salvar(e)
    auditar("pulada", e["slug"], n, et["motivo"])
    mostrar(e)


def proxima(e):
    seguintes = [m for m in e["perfil_etapas"] if m > e["atual"] and e["etapas"][str(m)]["status"] != "pulada"]
    if not seguintes:
        e["status"] = "concluida"
        try:
            os.remove(os.path.join(RAIZ, "atual"))
        except FileNotFoundError:
            pass
        return
    e["atual"] = seguintes[0]
    e["etapas"][str(e["atual"])]["status"] = "em_andamento"


def cmd_avancar(args):
    if not args:
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    et = etapa_atual(e)
    if et.get("gate") != "ok":
        sair(f"RECUSADO: gate da etapa {e['atual']} não aprovado.")
    if e["atual"] in COM_APROVACAO and not et.get("aprovado_em"):
        sair(f"RECUSADO: etapa {e['atual']} exige aprovação do usuário (pedir-aprovacao, resposta, aprovar).")
    et["status"] = "aprovada"
    anterior = e["atual"]
    proxima(e)
    salvar(e)
    auditar("concluida" if e["status"] == "concluida" else "avancou", e["slug"], anterior)
    mostrar(e)


def cmd_bloquear(args):
    if len(args) < 2:
        sair(__doc__, 2)
    e = carregar(args[0])
    e["status"] = "bloqueada"
    salvar(e)
    auditar("bloqueada", e["slug"], e["atual"], " ".join(args[1:]))
    mostrar(e)


def cmd_evento(args):
    if not args:
        sair(__doc__, 2)
    auditar(args[0], detalhe=" ".join(args[1:]) or None)


def cmd_relatorio(args):
    try:
        with open(os.path.join(RAIZ, "audit.jsonl"), encoding="utf-8") as f:
            eventos = [json.loads(linha) for linha in f if linha.strip()]
    except FileNotFoundError:
        sair("Sem trilha: .sentinela/audit.jsonl não existe.", 0)
    except json.JSONDecodeError as e:
        sair(f"ERRO: audit.jsonl corrompido ({e}).", 2)
    filtro = args[0] if args else None
    soltos = [e for e in eventos if not e.get("slug")]
    slugs = sorted({e["slug"] for e in eventos if e.get("slug")})
    if filtro:
        slugs = [filtro] if filtro in slugs else []
        if not slugs:
            sair(f"Sem eventos para '{filtro}'.", 0)
    for slug in slugs:
        ev = [e for e in eventos if e.get("slug") == slug]
        conta = {}
        for e in ev:
            conta[e["evento"]] = conta.get(e["evento"], 0) + 1
        falhas = {}
        for e in ev:
            if e["evento"] == "gate_falhou":
                falhas[e.get("etapa")] = falhas.get(e.get("etapa"), 0) + 1
        try:
            dur = datetime.fromisoformat(ev[-1]["ts"]) - datetime.fromisoformat(ev[0]["ts"])
            duracao = f"{int(dur.total_seconds() // 3600)}h{int(dur.total_seconds() % 3600 // 60):02d}"
        except (ValueError, TypeError):
            duracao = "?"
        final = next((e["evento"] for e in reversed(ev) if e["evento"] in ("concluida", "bloqueada")), "em andamento")
        print(f"## {slug}: {final}, {duracao}, {len(ev)} eventos")
        print("  gates reprovados por etapa: " + (", ".join(f"{k}: {v}" for k, v in sorted(falhas.items())) or "nenhum"))
        print(f"  aprovações: {conta.get('aprovada_pelo_usuario', 0)} verificadas, "
              f"{conta.get('aprovacao_nao_verificada', 0)} não verificadas")
        print(f"  escritas bloqueadas: {conta.get('escrita_bloqueada', 0)} · reaberturas: {conta.get('reaberta', 0)}")
    if not filtro:
        banco = sum(1 for e in soltos if e["evento"] == "banco_bloqueado")
        auditorias = [e for e in soltos if e["evento"] == "auditoria"]
        print(f"## geral: {banco} comandos de banco bloqueados, {len(auditorias)} auditorias registradas")
        for e in auditorias[-3:]:
            print(f"  {e['ts']} {e.get('detalhe', '')}")


def cmd_hook_turno(_):
    """Hook UserPromptSubmit / PostToolUse(AskUserQuestion): nunca bloqueia."""
    try:
        cwd = json.load(sys.stdin).get("cwd") or os.getcwd()
    except Exception:
        cwd = os.getcwd()
    d = os.path.abspath(cwd)
    while True:
        if os.path.isfile(os.path.join(d, RAIZ, "atual")):
            with open(os.path.join(d, RAIZ, "turno-usuario"), "w", encoding="utf-8") as f:
                f.write(f"{time.time()}\n")
            break
        pai = os.path.dirname(d)
        if pai == d:
            break
        d = pai
    sys.exit(0)


COMANDOS = {"init": cmd_init, "status": cmd_status, "gate": cmd_gate, "pedir-aprovacao": cmd_pedir,
            "aprovar": cmd_aprovar, "pular": cmd_pular, "avancar": cmd_avancar, "bloquear": cmd_bloquear,
            "evento": cmd_evento, "relatorio": cmd_relatorio, "hook-turno": cmd_hook_turno}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMANDOS:
        sair(__doc__, 2)
    COMANDOS[sys.argv[1]](sys.argv[2:])
