#!/usr/bin/env python3
"""Máquina de estados do pipeline --dev do sentinela, com trilha de auditoria.

O avanço entre etapas é decidido por este script, não pelo modelo: uma etapa só avança com o
gate aprovado e, nas etapas com aprovação, com uma resposta do usuário registrada DEPOIS do pedido.

Uso (em qualquer pasta do projeto: a raiz é a pasta com .sentinela/ mais próxima acima, senão a raiz do
git, senão a pasta atual; caminhos de arquivo nos argumentos são relativos à pasta atual):
  estado.py init <slug> [--perfil feature|express|bugfix|refactor|security-patch|infra] [--from N] [--substituir]
                                                    (outra feature em andamento: recusa; --substituir a pausa)
  estado.py status [slug]
  estado.py config <slug> teste "<comando>"         (comando de teste; {testes} = ids do testes.md na etapa 4)
  estado.py config <slug> contrato <arq> [--base-arquivo <arq>]   (contrato versionado para o check-openapi-diff)
  estado.py gate <slug> ok                          (roda as verificações da etapa; o resultado decide)
  estado.py gate <slug> ok --manual "<motivo>"      (sem verificação automática; fica como gate_manual na trilha)
  estado.py gate <slug> falhou "<detalhe>"
  estado.py pedir-aprovacao <slug> "<o que o usuário deve aprovar>"
  estado.py aprovar <slug> "<resumo da resposta do usuário>" [--nao-verificada]
  estado.py pular <slug> <etapa> "<motivo>"        (só etapas condicionais)
  estado.py avancar <slug>
  estado.py revisar <slug> pronto|nao-pronto "<resumo>" <artefato> [...]   (revisão independente; congela os artefatos)
  estado.py descongelar <slug> "<motivo>"          (usuário pediu mudanças: descarta a revisão da etapa)
  estado.py voltar <slug> <etapa> "<causa raiz>"   (volta controlada para 4 ou 5; no máximo 3 por feature)
  estado.py bloquear <slug> "<motivo>"
  estado.py evento <tipo> "<detalhe>"               (registro livre na trilha)
  estado.py relatorio [slug]                        (resumo da trilha: gates, aprovações, bloqueios, duração)
  estado.py ativar                                  (liga os hooks do sentinela: grava .sentinela/ativo)
  estado.py encerrar [--sem-relatorio "<motivo>"]   (desliga: na auditoria, só com o relatório válido)
  estado.py verificar-trilha [arquivo]              (confere a cadeia de hashes do audit.jsonl)
  estado.py hook-turno                              (hook: marca resposta do usuário; lê o payload no stdin)
  estado.py statusline                              (linha de status do Claude Code; lê o payload no stdin)

Arquivos de controle (só este script e os do sentinela escrevem neles; os hooks bloqueiam o resto):
.sentinela/<slug>/estado.json (assinado com HMAC), .sentinela/atual (feature em andamento),
.sentinela/turno-usuario (hora da última resposta do usuário, assinada), .sentinela/ativo e
.sentinela/audit.jsonl (só acréscimo, em cadeia de hashes). Chave do HMAC: ~/.sentinela/chave (0600).
Estado com assinatura que não confere: a operação é recusada e o evento estado_adulterado vai para a trilha.
Gate por etapa (rodado pelo script, com comando, código de saída e hash da saída gravados no estado e na trilha):
  3: check-openapi.py .sentinela/<slug>/openapi.yaml; check-ameacas.py .sentinela/<slug> (se há ameacas.md)
  4: comando de teste com os testes novos FALHANDO (código 1; outro código é erro de coleta); refactor: verdes
  5 e 6: comando de teste verde, check-trace.py .sentinela/<slug> e check-openapi-diff.py no contrato configurado
     (rota com QUEBRA só passa com "Quebra de contrato aceita: <MÉTODO> <rota>" no spec.md)
  1 e 2: sem verificação automática (os critérios dessas etapas são aprovados pelo usuário).
Configuração (config) só até a etapa 3: o usuário a vê no status antes de aprovar; depois fica travada.
<slug>: 1 a 64 caracteres, ^[a-z0-9][a-z0-9-]{0,63}$ (outro valor: saída 2).
Saída: 0 ok | 1 recusado (motivo no stdout) | 2 uso inválido.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _comum as comum  # noqa: E402

ETAPAS = {1: "diagnostico", 2: "desafio", 3: "contrato", 4: "modelagem", 5: "implementacao", 6: "validacao"}
COM_APROVACAO = {1, 2, 3}
CONDICIONAIS = {3}
PERFIS = {
    "feature": [1, 2, 3, 4, 5, 6],
    "express": [1, 4, 5, 6],
    "bugfix": [1, 4, 5, 6],
    "refactor": [1, 4, 5, 6],
    "security-patch": [1, 4, 5, 6],
    "infra": [1, 2, 4, 5, 6],
    "migracao": [1, 2, 4, 5, 6],
}
# Etapas com revisão independente (revisor que não produziu o artefato), por perfil.
REVISAO = {"feature": {3, 4}, "infra": {2, 4}, "security-patch": {4}, "migracao": {2, 4}}
MAX_TENTATIVAS = 3
MAX_RODADAS = 3
MAX_VOLTAS = 3
VOLTAS_PERMITIDAS = {4, 5}
RAIZ = ".sentinela"
CWD_ORIGINAL = os.getcwd()
S = os.path.dirname(os.path.abspath(__file__))


def sair(msg, codigo=1):
    print(msg)
    sys.exit(codigo)


def inteiro(valor, nome):
    """Inteiro de um argumento; senão, uso inválido (saída 2) sem traceback."""
    try:
        return int(valor)
    except (TypeError, ValueError):
        sair(f"uso inválido: {nome} deve ser um número inteiro (recebido: {valor!r}).", 2)


def commit():
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def auditar(evento, slug=None, etapa=None, detalhe=None, raiz=RAIZ, **extra):
    comum.registrar(raiz, evento, slug=slug, etapa=etapa, detalhe=detalhe, commit=commit(), **extra)


def do_usuario(caminho_arg):
    """Caminho dado pelo usuário (relativo à pasta onde ele rodou o comando) como relativo à raiz do projeto."""
    return os.path.relpath(os.path.abspath(os.path.join(CWD_ORIGINAL, caminho_arg)))


def caminho(slug):
    if not comum.slug_valido(slug):
        sair(comum.msg_slug(slug), 2)
    return os.path.join(RAIZ, slug, "estado.json")


def carregar(slug):
    try:
        with open(caminho(slug), encoding="utf-8") as f:
            e = json.load(f)
    except FileNotFoundError:
        sair(f"RECUSADO: feature '{slug}' não iniciada. Rode: estado.py init {slug}")
    except ValueError:
        e = None
    if not comum.estado_valido(e, caminho(slug)):
        auditar("estado_adulterado", slug, detalhe=f"{caminho(slug)}: assinatura não confere")
        sair(f"RECUSADO: estado adulterado: {caminho(slug)} foi alterado por fora do estado.py (assinatura não "
             "confere). Nada foi feito. Pare e mostre ao usuário; só ele pode descartar a feature (apagar "
             f".sentinela/{slug}/ fora do agente) e recomeçar com init.")
    return e


def salvar(e):
    os.makedirs(os.path.dirname(caminho(e["slug"])), exist_ok=True)
    tmp = caminho(e["slug"]) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(comum.assinar_estado(e), f, indent=2, ensure_ascii=False)
    os.replace(tmp, caminho(e["slug"]))


def etapa_atual(e):
    return e["etapas"][str(e["atual"])]


def exigir_andamento(e):
    if e["status"] != "em_andamento":
        sair(f"RECUSADO: feature '{e['slug']}' está {e['status'].upper()}.")


def precisa_revisao(e, n=None):
    return (n or e["atual"]) in REVISAO.get(e["perfil"], set())


def hash_arquivo(caminho_arq):
    try:
        with open(caminho_arq, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def revisao_valida(e):
    """None se a revisão da etapa atual está em dia; senão, o motivo da recusa."""
    if not precisa_revisao(e):
        return None
    rev = etapa_atual(e).get("revisao")
    if not rev:
        return f"etapa {e['atual']} exige revisão independente (estado.py revisar)."
    if rev["veredito"] == "nao-pronto":
        return (f"revisão da etapa {e['atual']} NÃO PRONTO (rodada {rev['rodadas']}/{MAX_RODADAS}): "
                "corrija, rode o gate e revise de novo.")
    mudaram = [a for a, h in rev["arquivos"].items() if hash_arquivo(a) != h]
    if mudaram:
        return f"artefato mudou depois da revisão ({', '.join(mudaram)}): revise de novo."
    return None


def exige_aprovacao(e):
    et = etapa_atual(e)
    return e["atual"] in COM_APROVACAO or (et.get("revisao") or {}).get("veredito") == "pendencias"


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
        if precisa_revisao(e) and revisao_valida(e):
            falta.append("revisão independente")
        if exige_aprovacao(e) and not et.get("aprovado_em"):
            falta.append("aprovação do usuário" + (" (pedida)" if et.get("pedido_em") else ""))
        print(f"Atual: {e['atual']} {ETAPAS[e['atual']]}  Falta: {', '.join(falta) or 'nada (rode avancar)'}")
    cfg = e.get("config") or {}
    if cfg:
        print("Config: " + "  ".join(f"{k}: {v}" for k, v in cfg.items()))
    if e.get("voltas"):
        print(f"Voltas: {len(e['voltas'])}/{MAX_VOLTAS} (" + "; ".join(f"{v['de']}→{v['para']}" for v in e["voltas"]) + ")")


def cmd_init(args):
    if not args:
        sair(__doc__, 2)
    slug, perfil, desde, substituir = args[0], "feature", None, False
    resto = args[1:]
    while resto:
        op = resto.pop(0)
        if op == "--substituir":
            substituir = True
        elif op.startswith("--perfil"):
            perfil = op.split("=", 1)[1] if "=" in op else (resto.pop(0) if resto else "")
        elif op.startswith("--from"):
            desde = op.split("=", 1)[1] if "=" in op else (resto.pop(0) if resto else "")
        else:
            sair(f"opção desconhecida: {op}", 2)
    if perfil not in PERFIS:
        sair(f"perfil inválido: {perfil}. Use: {', '.join(PERFIS)}", 2)
    caminho(slug)  # valida o slug antes de olhar a feature em andamento
    if desde is not None:
        desde = inteiro(desde, "--from")
    pausar_em_andamento(slug, substituir)

    if os.path.exists(caminho(slug)):
        if desde is None:
            sair(f"RECUSADO: '{slug}' já existe. Use status, ou init {slug} --from N para reabrir a partir da etapa N.")
        e = carregar(slug)
        n = desde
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


def pausar_em_andamento(slug, substituir):
    """Outra feature em andamento: recusa, ou com --substituir a pausa e registra na trilha."""
    try:
        with open(os.path.join(RAIZ, "atual"), encoding="utf-8") as f:
            anterior = f.read().strip()
    except FileNotFoundError:
        return
    if not anterior or anterior == slug or not os.path.exists(caminho(anterior)):
        return
    e = carregar(anterior)
    if e["status"] != "em_andamento":
        return
    if not substituir:
        sair(f"RECUSADO: a feature '{anterior}' está em andamento (etapa {e['atual']}). Termine-a, bloqueie-a, ou "
             f"rode init {slug} --substituir para pausá-la (retomar depois: init {anterior} --from N --substituir).")
    e["status"] = "pausada"
    salvar(e)
    auditar("pausada", anterior, e["atual"], f"substituída por {slug}")
    print(f"Feature '{anterior}' PAUSADA na etapa {e['atual']}.")


def cmd_status(args):
    slug = args[0] if args else None
    if not slug:
        try:
            with open(os.path.join(RAIZ, "atual"), encoding="utf-8") as f:
                slug = f.read().strip()
        except FileNotFoundError:
            sair("Nenhuma feature em andamento.", 0)
    mostrar(carregar(slug))


def cmd_config(args):
    if len(args) < 3 or args[1] not in ("teste", "contrato"):
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    if e["atual"] >= 4:
        sair(f"RECUSADO: a configuração fica travada a partir da etapa 4 (feature na etapa {e['atual']}). "
             f"Para mudar, o usuário reabre a feature: estado.py init {e['slug']} --from N.")
    cfg = e.setdefault("config", {})
    if args[1] == "teste":
        cfg["teste"] = " ".join(args[2:])
    else:
        resto = args[3:]
        cfg["contrato"] = do_usuario(args[2])
        cfg.pop("contrato_base", None)
        if resto[:1] == ["--base-arquivo"] and len(resto) == 2:
            cfg["contrato_base"] = do_usuario(resto[1])
        elif resto:
            sair(__doc__, 2)
    salvar(e)
    auditar("config", e["slug"], e["atual"], json.dumps(cfg, ensure_ascii=False))
    print("Config: " + "  ".join(f"{k}: {v}" for k, v in cfg.items()))


def ids_testes(pasta):
    """Testes citados no testes.md (| CA1 | tests/x.py::test_y | ...), para o {testes} do comando de teste."""
    try:
        with open(os.path.join(pasta, "testes.md"), encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return ""
    ids = re.findall(r"^\|\s*[A-Z]+\d+\s*\|\s*`?([^|`\s]+)`?\s*\|", texto, re.M)
    return " ".join(shlex.quote(i) for i in dict.fromkeys(ids))


def exige_zero(codigo, _saida):
    return codigo == 0, f"saída {codigo}"


def testes_verdes(codigo, _saida):
    return codigo == 0, "testes passaram" if codigo == 0 else f"testes falharam (saída {codigo})"


def testes_vermelhos(codigo, _saida):
    if codigo == 1:
        return True, "testes falham, como esperado (vermelho)"
    if codigo == 0:
        return False, "testes passaram: na etapa 4 os testes novos devem falhar (vermelho) pelo comportamento ausente"
    return False, f"saída {codigo}: erro de execução ou coleta, não falha de teste; corrija até falhar pelo motivo certo"


def quebras_aceitas(pasta):
    def avaliar(codigo, saida):
        if codigo == 0:
            return True, "sem quebra de contrato"
        if codigo != 1:
            return False, f"erro ao comparar contratos (saída {codigo})"
        try:
            achados = json.loads(saida[saida.index("{"):]).get("achados", [])
        except ValueError:
            return False, "saída do check-openapi-diff ilegível"
        try:
            with open(os.path.join(pasta, "spec.md"), encoding="utf-8") as f:
                spec = f.read()
        except OSError:
            spec = ""
        aceitas = {" ".join(m.split()) for m in re.findall(r"Quebra de contrato aceita:\s*([A-Z]+\s+\S+)", spec)}
        quebras = sorted({" ".join(a["rota"].split()) for a in achados if a.get("nivel") == "QUEBRA"})
        faltam = [q for q in quebras if q not in aceitas]
        if faltam:
            return False, f"quebra de contrato sem aceite no spec.md: {', '.join(faltam)}"
        return True, f"quebras aceitas no spec.md: {', '.join(quebras)}"
    return avaliar


def verificacoes(e):
    """([(comando, avaliador)], [avisos], erro): o que o gate da etapa atual roda."""
    n, pasta, cfg, py = e["atual"], os.path.join(RAIZ, e["slug"]), e.get("config") or {}, sys.executable
    itens, avisos = [], []
    if n == 3:
        itens.append(([py, os.path.join(S, "check-openapi.py"), os.path.join(pasta, "openapi.yaml")], exige_zero))
        if os.path.exists(os.path.join(pasta, "ameacas.md")):
            itens.append(([py, os.path.join(S, "check-ameacas.py"), pasta], exige_zero))
    elif n in (4, 5, 6):
        teste = cfg.get("teste")
        if not teste:
            return [], [], (f"sem comando de teste configurado: rode estado.py config {e['slug']} teste \"<comando>\" "
                            "(só até a etapa 3; depois, o usuário reabre a feature) ou gate ok --manual \"<motivo>\"")
        if n == 4:
            avaliar = testes_verdes if e["perfil"] == "refactor" else testes_vermelhos
            itens.append((teste.replace("{testes}", ids_testes(pasta)).strip(), avaliar))
        else:
            itens.append((teste.replace("{testes}", "").strip(), testes_verdes))
            itens.append(([py, os.path.join(S, "check-trace.py"), pasta], exige_zero))
            if cfg.get("contrato"):
                cmd = [py, os.path.join(S, "check-openapi-diff.py"), cfg["contrato"], "--json"]
                if cfg.get("contrato_base"):
                    cmd += ["--base-arquivo", cfg["contrato_base"]]
                itens.append((cmd, quebras_aceitas(pasta)))
            elif 3 in e["perfil_etapas"] and e["etapas"]["3"]["status"] != "pulada":
                return [], [], (f"a feature tem contrato (etapa 3) e nenhum contrato configurado para o "
                                f"check-openapi-diff.py: rode estado.py config {e['slug']} contrato <arquivo> "
                                "[--base-arquivo <base>] antes da etapa 4, ou gate ok --manual \"<motivo>\"")
            else:
                avisos.append("check-openapi-diff.py: pulado (feature sem contrato HTTP)")
    return itens, avisos, None


def rodar_verificacao(comando):
    raiz = os.path.dirname(os.path.abspath(RAIZ))
    try:
        tempo = int(os.environ.get("SENTINELA_GATE_TIMEOUT", "1800"))
    except ValueError:
        tempo = 1800
    try:
        r = subprocess.run(comando, shell=isinstance(comando, str), capture_output=True, text=True, cwd=raiz,
                           stdin=subprocess.DEVNULL, timeout=tempo)
        codigo, saida = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        codigo, saida = 124, f"tempo esgotado ({tempo} s)"
    except OSError as ex:
        codigo, saida = 127, str(ex)
    texto = comando if isinstance(comando, str) else shlex.join(
        os.path.relpath(c, raiz) if os.path.isabs(c) and c.startswith(raiz) else c for c in comando)
    if not isinstance(comando, str):
        texto = texto.replace(sys.executable, "python3").replace(S + os.sep, "$S/")
    return {"comando": texto, "codigo": codigo,
            "saida_sha256": hashlib.sha256(saida.encode("utf-8", "replace")).hexdigest()}, saida


def gate_falhou(e, et, detalhe, registros=None):
    et["gate"], et["tentativas"] = "falhou", et["tentativas"] + 1
    auditar("gate_falhou", e["slug"], e["atual"], detalhe, **({"verificacoes": registros} if registros else {}))
    if et["tentativas"] >= MAX_TENTATIVAS:
        e["status"] = "bloqueada"
        salvar(e)
        auditar("bloqueada", e["slug"], e["atual"], f"{MAX_TENTATIVAS} falhas de gate")
        sair(f"BLOQUEADA na etapa {e['atual']}: {MAX_TENTATIVAS} falhas de gate. Pare e reporte ao usuário.")
    salvar(e)
    sair(f"Gate da etapa {e['atual']} REPROVADO (tentativa {et['tentativas']}/{MAX_TENTATIVAS}). Corrija na mesma etapa.")


def cmd_gate(args):
    if len(args) < 2 or args[1] not in ("ok", "falhou"):
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    et, resto = etapa_atual(e), args[2:]
    if args[1] == "falhou":
        print(f"Gate da etapa {e['atual']}: falha declarada.")
        gate_falhou(e, et, " ".join(resto) or None)
    if "--manual" in resto:
        motivo = " ".join(a for a in resto if a != "--manual").strip()
        if not motivo:
            sair('uso: estado.py gate <slug> ok --manual "<motivo>" (o motivo é obrigatório)', 2)
        et.update(gate="ok", gate_manual=motivo)
        et.pop("verificacoes", None)
        salvar(e)
        auditar("gate_manual", e["slug"], e["atual"], motivo)
        print(f"Gate da etapa {e['atual']} APROVADO MANUALMENTE (sem verificação automática): {motivo}. "
              "Fica em destaque na trilha e no relatório.")
        return
    itens, avisos, erro = verificacoes(e)
    if erro:
        print(f"✘ {erro}")
        gate_falhou(e, et, erro)
    registros, falhas = [], []
    for comando, avaliar in itens:
        reg, saida = rodar_verificacao(comando)
        ok, msg = avaliar(reg["codigo"], saida)
        registros.append(reg)
        print(f"{'✔' if ok else '✘'} {reg['comando']}: {msg}")
        if not ok:
            falhas.append(f"{reg['comando']}: {msg}")
            cauda = saida.strip().splitlines()[-15:]
            if cauda:
                print("  " + "\n  ".join(cauda))
    for a in avisos:
        print(f"· {a}")
    et["verificacoes"] = registros
    et.pop("gate_manual", None)
    if falhas:
        gate_falhou(e, et, "; ".join(falhas)[:500], registros)
    if not itens:
        print(f"Etapa {e['atual']}: sem verificação automática; os critérios são aprovados pelo usuário.")
    et["gate"] = "ok"
    salvar(e)
    auditar("gate_ok", e["slug"], e["atual"], "; ".join(avisos) or None, verificacoes=registros)
    print(f"Gate da etapa {e['atual']} APROVADO.")


def cmd_pedir(args):
    if len(args) < 2:
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    if not exige_aprovacao(e):
        sair(f"RECUSADO: etapa {e['atual']} não tem aprovação do usuário.")
    et = etapa_atual(e)
    if et.get("gate") != "ok":
        sair("RECUSADO: aprove o gate da etapa antes de pedir aprovação ao usuário.")
    motivo = revisao_valida(e)
    if motivo:
        sair(f"RECUSADO: {motivo}")
    et["pedido_em"] = time.time()
    et.pop("aprovado_em", None)
    salvar(e)
    auditar("aprovacao_pedida", e["slug"], e["atual"], " ".join(args[1:]))
    print("Pedido registrado. Pergunte ao usuário e ESPERE a resposta antes de rodar aprovar.")


def ultimo_turno():
    quando, valido = comum.ler_turno(os.path.dirname(os.path.abspath(RAIZ)))
    if not valido:
        auditar("estado_adulterado", detalhe="turno-usuario com assinatura que não confere")
    return quando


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
    if sem_hook:
        if not comum.instalacao_sem_hooks():
            auditar("nao_verificada_recusada", e["slug"], e["atual"], "hooks instalados")
            sair("RECUSADO: --nao-verificada só vale em instalação sem hooks (install.sh / install-kiro.sh). Com o "
                 "plugin, o hook registra a resposta do usuário: pergunte, espere e rode aprovar sem a opção.")
        if os.path.exists(os.path.join(RAIZ, "turno-usuario")):
            auditar("nao_verificada_recusada", e["slug"], e["atual"], "turno-usuario existe")
            sair("RECUSADO: --nao-verificada não vale aqui: o hook já registra as respostas do usuário "
                 "(.sentinela/turno-usuario existe). Pergunte, espere e rode aprovar sem a opção.")
    if not sem_hook and ultimo_turno() <= et["pedido_em"]:
        sair("RECUSADO: não há resposta do usuário depois do pedido. Pergunte e espere a resposta.")
    motivo = revisao_valida(e)
    if motivo:
        sair(f"RECUSADO: {motivo}")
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
    n = inteiro(args[1], "<etapa>")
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
    motivo = revisao_valida(e)
    if motivo:
        sair(f"RECUSADO: {motivo}")
    if exige_aprovacao(e) and not et.get("aprovado_em"):
        sair(f"RECUSADO: etapa {e['atual']} exige aprovação do usuário (pedir-aprovacao, resposta, aprovar)."
             + (" A revisão terminou com pendências: mostre-as ao usuário." if e["atual"] not in COM_APROVACAO else ""))
    et["status"] = "aprovada"
    anterior = e["atual"]
    proxima(e)
    salvar(e)
    auditar("concluida" if e["status"] == "concluida" else "avancou", e["slug"], anterior)
    mostrar(e)


def cmd_revisar(args):
    if len(args) < 4 or args[1] not in ("pronto", "nao-pronto"):
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    if not precisa_revisao(e):
        sair(f"RECUSADO: etapa {e['atual']} não tem revisão independente no perfil {e['perfil']}.")
    et = etapa_atual(e)
    if et.get("gate") != "ok":
        sair("RECUSADO: aprove o gate da etapa antes da revisão.")
    resumo, arquivos = args[2], args[3:]
    hashes = {}
    for a in arquivos:
        a = do_usuario(a)
        if a.startswith("..") or os.path.isabs(a):
            sair(f"RECUSADO: artefato fora do projeto: {a}", 2)
        h = hash_arquivo(a)
        if not h:
            sair(f"RECUSADO: artefato não encontrado: {a}", 2)
        hashes[a] = h
    anterior = et.get("revisao") or {}
    rodadas = anterior.get("rodadas", 0) + 1
    veredito = args[1]
    if veredito == "nao-pronto" and rodadas >= MAX_RODADAS:
        veredito = "pendencias"
    et["revisao"] = {"veredito": veredito, "rodadas": rodadas, "resumo": resumo, "arquivos": hashes,
                     "em": time.time()}
    et.pop("aprovado_em", None)
    et.pop("pedido_em", None)
    salvar(e)
    auditar(f"revisao_{veredito.replace('-', '_')}", e["slug"], e["atual"], f"rodada {rodadas}: {resumo}")
    if veredito == "pronto":
        print(f"Revisão PRONTO. Artefatos congelados até a etapa avançar: {', '.join(hashes)}.")
    elif veredito == "pendencias":
        print(f"Revisão com PENDÊNCIAS após {MAX_RODADAS} rodadas. Artefatos congelados. Mostre as pendências ao "
              "usuário e peça aprovação (pedir-aprovacao) antes de avançar.")
    else:
        print(f"Revisão NÃO PRONTO (rodada {rodadas}/{MAX_RODADAS}). Corrija os apontamentos, rode o gate e revise de novo.")


def cmd_descongelar(args):
    if len(args) < 2:
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    et = etapa_atual(e)
    if not et.get("revisao"):
        sair("Nada a descongelar: a etapa não tem revisão.", 0)
    et.pop("revisao")
    et.pop("aprovado_em", None)
    et.pop("pedido_em", None)
    et["gate"] = None
    salvar(e)
    auditar("descongelada", e["slug"], e["atual"], " ".join(args[1:]))
    print(f"Revisão da etapa {e['atual']} descartada. Ajuste, rode o gate e revise de novo.")


def cmd_voltar(args):
    if len(args) < 3 or not args[1].isdigit():
        sair(__doc__, 2)
    e = carregar(args[0])
    exigir_andamento(e)
    alvo, causa = int(args[1]), " ".join(args[2:])
    if alvo not in VOLTAS_PERMITIDAS or alvo not in e["perfil_etapas"] or alvo >= e["atual"]:
        sair(f"RECUSADO: só é possível voltar para uma etapa anterior entre {sorted(VOLTAS_PERMITIDAS)} do perfil.")
    voltas = e.setdefault("voltas", [])
    if len(voltas) >= MAX_VOLTAS:
        e["status"] = "bloqueada"
        salvar(e)
        auditar("bloqueada", e["slug"], e["atual"], f"{MAX_VOLTAS} voltas esgotadas: {causa}")
        sair(f"BLOQUEADA: {MAX_VOLTAS} voltas já usadas. Pare e reporte a causa raiz ao usuário.")
    voltas.append({"de": e["atual"], "para": alvo, "causa": causa, "ts": time.time()})
    for m in e["perfil_etapas"]:
        if m >= alvo and e["etapas"][str(m)]["status"] != "pulada":
            e["etapas"][str(m)] = {"status": "pendente", "tentativas": 0}
    e["etapas"][str(alvo)]["status"] = "em_andamento"
    anterior, e["atual"] = e["atual"], alvo
    salvar(e)
    auditar("voltou", e["slug"], anterior, f"para {alvo} ({len(voltas)}/{MAX_VOLTAS}): {causa}")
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
    if args and not comum.slug_valido(args[0]):
        sair(comum.msg_slug(args[0]), 2)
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
        manuais = [f"{e.get('etapa')} ({e.get('detalhe', '')})" for e in ev if e["evento"] == "gate_manual"]
        if manuais:
            print(f"  ATENÇÃO: gate manual na etapa {', '.join(manuais)}: sem verificação automática.")
        nao_verif = [str(e.get("etapa")) for e in ev if e["evento"] == "aprovacao_nao_verificada"]
        if nao_verif:
            print(f"  ATENÇÃO: aprovação NÃO verificada (sem hook, a resposta do usuário não foi registrada) na "
                  f"etapa {', '.join(nao_verif)}: confirme com o usuário antes de dar a feature por aceita.")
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
    except Exception:  # noqa: BLE001 - hook nunca falha: payload ausente, inválido ou de formato inesperado
        cwd = os.getcwd()
    d = comum.achar_sentinela(cwd)
    if d and os.path.isfile(os.path.join(d, RAIZ, "atual")):
        with open(os.path.join(d, RAIZ, "turno-usuario"), "w", encoding="utf-8") as f:
            f.write(comum.texto_turno(d, time.time()))
    sys.exit(0)


def cmd_ativar(_):
    os.makedirs(RAIZ, exist_ok=True)
    with open(os.path.join(RAIZ, "ativo"), "w", encoding="utf-8") as f:
        f.write(f"{int(time.time())}\n")
    auditar("sentinela_ativado")
    print("Sentinela ativo: bloqueio de banco, travas de escrita e guardião ligados (até 'estado.py encerrar').")


def execucao_dev(raiz, inicio):
    """A execução (desde o ativar) foi do --dev: há feature em andamento ou eventos de feature na trilha."""
    import guardiao
    if guardiao.em_dev(raiz):
        return True
    try:
        with open(os.path.join(raiz, RAIZ, "audit.jsonl"), encoding="utf-8") as f:
            for linha in f:
                try:
                    ev = json.loads(linha)
                    if ev.get("slug") and datetime.fromisoformat(ev["ts"]).timestamp() >= inicio - 1:
                        return True
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        pass
    return False


def cmd_encerrar(args):
    marca = os.path.join(RAIZ, "ativo")
    if not os.path.exists(marca):
        sair("Sentinela já estava inativo.", 0)
    raiz = os.path.dirname(os.path.abspath(RAIZ))
    if args[:1] == ["--sem-relatorio"]:
        motivo = " ".join(args[1:]).strip()
        if not motivo:
            sair('uso: estado.py encerrar --sem-relatorio "<motivo>" (o motivo é obrigatório)', 2)
        os.remove(marca)
        auditar("encerrado_sem_relatorio", detalhe=motivo)
        sair(f"Sentinela encerrado SEM relatório ({motivo}). Fica em destaque na trilha; mostre ao usuário.", 0)
    elif args:
        sair(__doc__, 2)
    import guardiao
    inicio = comum.ativo(raiz)
    if inicio is None:
        detalhe = "marcador vencido (mais de 12 h)"
    elif execucao_dev(raiz, inicio):
        detalhe = "--dev"
    else:
        problemas = guardiao.problemas_encerramento(raiz, inicio)
        if problemas:
            sair("RECUSADO: a auditoria ainda não pode encerrar:\n- " + "\n- ".join(problemas)
                 + "\nCorrija (o relatório só sai do relatorio.py montar) e rode encerrar de novo. Se a execução "
                   "falhou e não haverá relatório: estado.py encerrar --sem-relatorio \"<motivo>\".")
        rel = guardiao.relatorio_desta_execucao(raiz, inicio)
        detalhe = f"relatório {os.path.relpath(rel, raiz)}"
    os.remove(marca)
    auditar("sentinela_encerrado", detalhe=detalhe)
    print(f"Sentinela encerrado ({detalhe}).")


def cmd_verificar_trilha(args):
    arq = os.path.join(CWD_ORIGINAL, args[0]) if args else os.path.join(RAIZ, "audit.jsonl")
    if args and not os.path.isfile(arq):
        sair(f"ERRO: trilha não encontrada: {args[0]}", 2)
    total, legado, problema = comum.verificar_trilha(arq)
    if problema:
        sair(f"ADULTERADA: {arq}, linha {problema[0]}: {problema[1]}.")
    print(f"Trilha íntegra: {total} linha(s)" + (f", {legado} anteriores à cadeia (não conferidas)" if legado else "")
          + ".")


def cmd_statusline(_):
    """Linha de status do Claude Code: nunca falha, imprime nada fora de uma feature em andamento."""
    try:
        d = json.load(sys.stdin)
        cwd = (d.get("workspace") or {}).get("current_dir") or d.get("cwd") or os.getcwd()
    except Exception:  # noqa: BLE001 - linha de status nunca falha: payload de formato inesperado
        cwd = os.getcwd()
    try:
        pasta = comum.achar_sentinela(cwd)
        if not pasta or not os.path.isfile(os.path.join(pasta, RAIZ, "atual")):
            return
        with open(os.path.join(pasta, RAIZ, "atual"), encoding="utf-8") as f:
            slug = f.read().strip()
        if not comum.slug_valido(slug):
            return
        with open(os.path.join(pasta, RAIZ, slug, "estado.json"), encoding="utf-8") as f:
            e = json.load(f)
        if e.get("status") != "em_andamento":
            return
        etapas = e["perfil_etapas"]
        pos = etapas.index(e["atual"]) + 1
        et = etapa_atual(e)
        extra = ""
        nao_verif = [n for n in etapas if e["etapas"][str(n)].get("verificada") is False]
        if nao_verif:
            extra += f" · ⚠ aprovação NÃO VERIFICADA (etapa {', '.join(map(str, nao_verif))})"
        if et.get("pedido_em") and not et.get("aprovado_em"):
            extra += " · aguardando sua aprovação"
        elif (et.get("revisao") or {}).get("veredito") in ("pronto", "pendencias"):
            extra += " · revisado (congelado)"
        print(f"sentinela ▶ {slug} {pos}/{len(etapas)} {ETAPAS[e['atual']]}{extra}")
    except Exception:  # noqa: BLE001 - linha de status nunca falha: estado ilegível não imprime nada
        return


COMANDOS = {"init": cmd_init, "status": cmd_status, "gate": cmd_gate, "config": cmd_config, "pedir-aprovacao": cmd_pedir,
            "aprovar": cmd_aprovar, "pular": cmd_pular, "avancar": cmd_avancar, "bloquear": cmd_bloquear,
            "evento": cmd_evento, "relatorio": cmd_relatorio, "hook-turno": cmd_hook_turno,
            "revisar": cmd_revisar, "descongelar": cmd_descongelar, "voltar": cmd_voltar,
            "statusline": cmd_statusline, "ativar": cmd_ativar, "encerrar": cmd_encerrar,
            "verificar-trilha": cmd_verificar_trilha}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMANDOS:
        sair(__doc__, 2)
    if sys.argv[1] not in ("hook-turno", "statusline"):  # hooks acham a raiz pelo cwd do payload
        os.chdir(comum.achar_raiz(CWD_ORIGINAL))
    COMANDOS[sys.argv[1]](sys.argv[2:])
