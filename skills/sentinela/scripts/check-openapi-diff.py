#!/usr/bin/env python3
"""Gate de quebra de contrato do sentinela: compara o contrato OpenAPI atual com o da base.

Uso (na raiz do repositório):
  check-openapi-diff.py <contrato> [base] [--base-arquivo <arq>] [--rota "<MÉTODO /path>"]... [--consumidores <arq>]
                        [--json] [--interno]

  <contrato>        contrato atual (arquivo do working tree).
  [base]            branch ou commit de comparação. Padrão: o mesmo de changed-files.sh
                    (origin/HEAD, origin/main, origin/master, main, master). O contrato da base é lido
                    num git worktree temporário, para que $ref relativos a outros arquivos funcionem.
  --base-arquivo    compara com este arquivo em vez da base do git (ex.: contrato atual do projeto
                    contra .sentinela/<slug>/openapi.yaml no --dev).
  --rota            só achados desta rota (repetível). "GET /cameras/{id}" ou "/cameras/{id}" (todos os métodos);
                    o nome do parâmetro de path não importa.
  --consumidores    mapa de consumidores (padrão: api-consumers.yaml ao lado do contrato ou na raiz).
  --json            saída estruturada em JSON.
  --interno         não usa o oasdiff mesmo se instalado.

Motor: oasdiff (`oasdiff breaking`), se estiver no PATH; senão, a comparação interna, que cobre:
rota/método removido, status 2xx removido, parâmetro novo obrigatório ou que virou obrigatório,
tipo de parâmetro alterado, body que virou obrigatório, campo novo obrigatório no request,
campo removido/que virou opcional/com tipo alterado na resposta, valor de enum removido no request ou
novo na resposta (salvo x-extensible-enum), segurança exigida onde antes era pública.
Aviso: parâmetro removido. Renomear parâmetro de path ({id} -> {cameraId}) não é quebra.

Saída: 0 sem quebra (pode ter avisos) | 1 QUEBRA | 2 erro (arquivo inválido, ref inexistente, uso).
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

METODOS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
NIVEL_OASDIFF = {3: "QUEBRA", 2: "AVISO"}


def erro(msg):
    print(f"ERRO: {msg}")
    sys.exit(2)


# ---------------------------------------------------------------- leitura e $ref
def carregar(caminho):
    texto = Path(caminho).read_text(encoding="utf-8")
    if str(caminho).endswith(".json"):
        return json.loads(texto)
    try:
        import yaml
    except ImportError:
        erro("PyYAML não instalado; use contrato em JSON ou instale pyyaml.")
    return yaml.safe_load(texto)


class Resolvedor:
    """Resolve $ref internos (#/...) e relativos a outros arquivos (arq.yaml#/...)."""

    def __init__(self, raiz_arquivo):
        self.cache = {}
        self.raiz = str(Path(raiz_arquivo).resolve())
        self.doc(self.raiz)

    def doc(self, caminho):
        if caminho not in self.cache:
            try:
                self.cache[caminho] = carregar(caminho)
            except (OSError, ValueError) as e:
                erro(f"não foi possível ler {caminho}: {e}")
            except Exception as e:  # noqa: BLE001 - YAML inválido levanta tipos variados
                erro(f"não foi possível ler {caminho}: {e}")
        return self.cache[caminho]

    def resolver(self, obj, origem=None, vistos=None):
        """Devolve (objeto resolvido, arquivo de origem). Para em ciclos."""
        origem = origem or self.raiz
        vistos = vistos or set()
        while isinstance(obj, dict) and isinstance(obj.get("$ref"), str):
            ref = obj["$ref"]
            arq, _, ponteiro = ref.partition("#")
            if arq:
                origem = str((Path(origem).parent / arq).resolve())
            chave = (origem, ponteiro)
            if chave in vistos:
                return {}, origem
            vistos.add(chave)
            alvo = self.doc(origem)
            for parte in [p for p in ponteiro.split("/") if p]:
                parte = parte.replace("~1", "/").replace("~0", "~")
                alvo = alvo.get(parte, {}) if isinstance(alvo, dict) else {}
            obj = alvo
        return obj, origem


# ---------------------------------------------------------------- modelo normalizado
def norm_path(p):
    return re.sub(r"\{[^}]+\}", "{}", p)


def operacoes(res):
    spec = res.doc(res.raiz)
    if not isinstance(spec, dict) or not str(spec.get("openapi", spec.get("swagger", ""))):
        erro(f"{res.raiz} não parece um contrato OpenAPI.")
    seg_global = spec.get("security") or []
    ops = {}
    for path, item in (spec.get("paths") or {}).items():
        item, orig = res.resolver(item)
        if not isinstance(item, dict):
            continue
        params_path = item.get("parameters") or []
        for m in METODOS:
            op = item.get(m)
            if not isinstance(op, dict):
                continue
            ops[(m.upper(), norm_path(path))] = {
                "path": path, "op": op, "origem": orig,
                "params": params_path + (op.get("parameters") or []),
                "seguranca": op["security"] if "security" in op else seg_global,
            }
    return ops


def tipo(schema):
    t = schema.get("type") if isinstance(schema, dict) else None
    return tuple(sorted(t)) if isinstance(t, list) else t


def mapa_params(res, info):
    """Parâmetros por (local, nome). Parâmetro de path vira (path, posição): renomear {id} não quebra."""
    posicoes = re.findall(r"\{([^}]+)\}", info["path"])
    out = {}
    for p in info["params"]:
        p, orig = res.resolver(p, info["origem"])
        if isinstance(p, dict) and p.get("name") and p.get("in"):
            schema, _ = res.resolver(p.get("schema") or {}, orig)
            nome = p["name"]
            if p["in"] == "path" and nome in posicoes:
                nome = f"#{posicoes.index(nome) + 1}"
            out[(p["in"], nome)] = {"obrig": bool(p.get("required")) or p["in"] == "path", "tipo": tipo(schema)}
    return out


def schema_json(res, corpo, origem):
    corpo, orig = res.resolver(corpo or {}, origem)
    conteudo = (corpo or {}).get("content") or {}
    for mt, v in conteudo.items():
        if "json" in mt and isinstance(v, dict):
            return v.get("schema") or {}, orig
    return None, orig


def comparar_schema(rb, sb, ob, rr, sr, orr, onde, lado, achados, prof=0):
    """lado = 'request' ou 'response'. Achados: lista de (nível, mensagem)."""
    if prof > 15:
        return
    sb, ob = rb.resolver(sb or {}, ob)
    sr, orr = rr.resolver(sr or {}, orr)
    if not isinstance(sb, dict) or not isinstance(sr, dict):
        return
    tb, tr = tipo(sb), tipo(sr)
    if tb and tr and tb != tr:
        achados.append(("QUEBRA", f"{onde}: tipo alterado de {tb} para {tr}"))
        return
    eb, er = sb.get("enum"), sr.get("enum")
    if isinstance(eb, list) and isinstance(er, list):
        if lado == "request" and set(map(str, eb)) - set(map(str, er)):
            achados.append(("QUEBRA", f"{onde}: valores de enum removidos {sorted(set(map(str, eb)) - set(map(str, er)))}"))
        if lado == "response" and set(map(str, er)) - set(map(str, eb)) and not sr.get("x-extensible-enum"):
            achados.append(("QUEBRA", f"{onde}: valores de enum novos na resposta {sorted(set(map(str, er)) - set(map(str, eb)))}"
                                      " (cliente pode não tratar; se a lista cresce, declare x-extensible-enum)"))
    if (tb == "array" or "items" in sb) and ("items" in sr):
        comparar_schema(rb, sb.get("items"), ob, rr, sr.get("items"), orr, f"{onde}[]", lado, achados, prof + 1)
    pb, pr = sb.get("properties") or {}, sr.get("properties") or {}
    reqb, reqr = set(sb.get("required") or []), set(sr.get("required") or [])
    if lado == "response":
        for nome in pb:
            if nome not in pr and not sr.get("additionalProperties"):
                achados.append(("QUEBRA", f"{onde}: campo '{nome}' removido"))
            elif nome in reqb and nome not in reqr:
                achados.append(("QUEBRA", f"{onde}: campo '{nome}' deixou de ser obrigatório (cliente pode receber sem ele)"))
    else:
        for nome in reqr - reqb:
            achados.append(("QUEBRA", f"{onde}: campo '{nome}' passou a ser obrigatório"))
    for nome in set(pb) & set(pr):
        comparar_schema(rb, pb[nome], ob, rr, pr[nome], orr, f"{onde}.{nome}", lado, achados, prof + 1)


def diff_interno(arq_base, arq_atual):
    rb, rr = Resolvedor(arq_base), Resolvedor(arq_atual)
    ob, oa = operacoes(rb), operacoes(rr)
    achados = []
    for chave, b in sorted(ob.items()):
        rota = f"{chave[0]} {b['path']}"
        a = oa.get(chave)
        if a is None:
            mesmo_path = any(k[1] == chave[1] for k in oa)
            achados.append((rota, "QUEBRA", "método removido" if mesmo_path else "rota removida"))
            continue
        loc = []
        if not b["seguranca"] and a["seguranca"]:
            loc.append(("QUEBRA", "passou a exigir autenticação (era pública)"))
        pb, pa = mapa_params(rb, b), mapa_params(rr, a)
        for k, v in pa.items():
            if v["obrig"] and (k not in pb or not pb[k]["obrig"]):
                loc.append(("QUEBRA", f"parâmetro {k[0]} '{k[1]}' novo ou passou a ser obrigatório"))
            elif k in pb and pb[k]["tipo"] and v["tipo"] and pb[k]["tipo"] != v["tipo"]:
                loc.append(("QUEBRA", f"parâmetro {k[0]} '{k[1]}': tipo alterado de {pb[k]['tipo']} para {v['tipo']}"))
        for k in pb.keys() - pa.keys():
            if k[0] != "path":
                loc.append(("AVISO", f"parâmetro {k[0]} '{k[1]}' removido (clientes que o enviam passam a ser ignorados)"))
        cb, ob_ = rb.resolver(b["op"].get("requestBody") or {}, b["origem"])
        ca, oa_ = rr.resolver(a["op"].get("requestBody") or {}, a["origem"])
        if ca.get("required") and not cb.get("required"):
            loc.append(("QUEBRA", "corpo da requisição passou a ser obrigatório"))
        sb, osb = schema_json(rb, cb, ob_)
        sa, osa = schema_json(rr, ca, oa_)
        if sb is not None and sa is not None:
            comparar_schema(rb, sb, osb, rr, sa, osa, "request", "request", loc)
        respb = b["op"].get("responses") or {}
        respa = a["op"].get("responses") or {}
        for status, rbody in respb.items():
            if not str(status).startswith("2"):
                continue
            if status not in respa:
                loc.append(("QUEBRA", f"resposta {status} removida"))
                continue
            s1, o1 = schema_json(rb, rbody, b["origem"])
            s2, o2 = schema_json(rr, respa[status], a["origem"])
            if s1 is not None and s2 is not None:
                comparar_schema(rb, s1, o1, rr, s2, o2, f"resposta {status}", "response", loc)
        achados += [(rota, nivel, msg) for nivel, msg in loc]
    return [{"rota": r, "nivel": n, "mensagem": m} for r, n, m in achados]


# ---------------------------------------------------------------- oasdiff
def diff_oasdiff(arq_base, arq_atual):
    r = subprocess.run(["oasdiff", "breaking", arq_base, arq_atual, "--format", "json"],
                       capture_output=True, text=True, timeout=120, check=False)
    if r.returncode != 0 and not r.stdout.strip():
        erro(f"oasdiff falhou: {r.stderr.strip()[:500]}")
    try:
        itens = json.loads(r.stdout or "[]") or []
    except json.JSONDecodeError:
        erro(f"saída do oasdiff não é JSON: {r.stdout[:300]}")
    out = []
    for i in itens:
        nivel = NIVEL_OASDIFF.get(i.get("level"))
        if not nivel:
            continue
        out.append({"rota": f"{i.get('operation', '?')} {i.get('path', '')}".strip(), "nivel": nivel,
                    "mensagem": i.get("text") or i.get("id", ""), "id": i.get("id")})
    return out


# ---------------------------------------------------------------- git e consumidores
def git(*args, cwd=None):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd, timeout=60, check=False)


def ref_valida(ref):
    if ref.startswith("-"):
        erro(f"ref inválida: {ref}")
    r = git("rev-parse", "--verify", "-q", "--end-of-options", f"{ref}^{{commit}}")
    if r.returncode != 0:
        erro(f"ref não encontrada: {ref}")
    return r.stdout.strip()


def base_padrao():
    for c in ("origin/HEAD", "origin/main", "origin/master", "main", "master"):
        if git("rev-parse", "--verify", "-q", "--end-of-options", c).returncode == 0:
            return c
    erro("nenhuma base encontrada (origin/HEAD, main, master); informe a base.")
    return None


def carregar_consumidores(caminho):
    if not caminho:
        return None
    try:
        dados = carregar(caminho) or []
    except Exception as e:  # noqa: BLE001 - YAML ou JSON inválido: o tipo do erro do parser varia
        erro(f"não foi possível ler {caminho}: {e}")
    mapa = []
    for item in dados if isinstance(dados, list) else []:
        if not isinstance(item, dict) or not item.get("rota"):
            continue
        partes = str(item["rota"]).split(None, 1)
        metodo, path = (partes[0].upper(), partes[1]) if len(partes) == 2 else ("*", partes[0])
        mapa.append((metodo, norm_path(path), [str(c) for c in item.get("consumidores") or []]))
    return mapa


def consumidores_da_rota(mapa, rota):
    metodo, _, path = rota.partition(" ")
    out = []
    for m, p, cons in mapa:
        if p == norm_path(path) and m in ("*", metodo.upper()):
            out += cons
    return sorted(set(out))


# ---------------------------------------------------------------- main
def main():
    args = sys.argv[1:]
    opcoes = {"--json": False, "--interno": False}
    valores = {"--base-arquivo": None, "--consumidores": None}
    rotas = []
    posicionais = []
    while args:
        a = args.pop(0)
        if a in opcoes:
            opcoes[a] = True
        elif a == "--rota":
            if not args:
                erro("--rota exige um valor")
            rotas.append(args.pop(0))
        elif a in valores:
            if not args:
                erro(f"{a} exige um valor")
            valores[a] = args.pop(0)
        elif a.startswith("-"):
            erro(f"opção desconhecida: {a}\n\n{__doc__}")
        else:
            posicionais.append(a)
    if not 1 <= len(posicionais) <= 2 or (valores["--base-arquivo"] and len(posicionais) == 2):
        print(__doc__)
        sys.exit(2)
    contrato = Path(posicionais[0])
    if not contrato.is_file():
        erro(f"contrato não encontrado: {contrato}")

    temp = None
    descricao_base = valores["--base-arquivo"]
    try:
        if descricao_base:
            arq_base = Path(descricao_base)
            if not arq_base.is_file():
                erro(f"arquivo base não encontrado: {arq_base}")
        else:
            topo = git("rev-parse", "--show-toplevel")
            if topo.returncode != 0:
                erro("não é um repositório git (use --base-arquivo).")
            raiz = Path(topo.stdout.strip()).resolve()
            try:
                relativo = contrato.resolve().relative_to(raiz)
            except ValueError:
                erro(f"contrato fora do repositório: {contrato}")
            base = posicionais[1] if len(posicionais) == 2 else base_padrao()
            commit = ref_valida(base)
            mb = git("merge-base", "HEAD", commit)
            if mb.returncode == 0 and mb.stdout.strip():
                commit = mb.stdout.strip()  # como changed-files.sh: ignora o que entrou na base depois do branch
            descricao_base = f"{base} (merge-base {commit[:10]}):{relativo}"
            if git("cat-file", "-e", f"{commit}:{relativo.as_posix()}").returncode != 0:
                resultado(contrato, descricao_base, "nenhum", [], None, opcoes["--json"], novo=True)
                return 0
            temp = Path(tempfile.mkdtemp(prefix="sentinela-base-"))
            r = git("worktree", "add", "--detach", "-q", str(temp / "wt"), commit)
            if r.returncode != 0:
                erro(f"git worktree falhou: {r.stderr.strip()}")
            arq_base = temp / "wt" / relativo

        usar_oasdiff = shutil.which("oasdiff") and not opcoes["--interno"]
        achados = diff_oasdiff(str(arq_base), str(contrato)) if usar_oasdiff else diff_interno(arq_base, contrato)
        if rotas:
            filtro = [(m, norm_path(p)) for m, p in (r.split(None, 1) if " " in r.strip() else ("*", r)
                                                       for r in (x.strip() for x in rotas))]
            achados = [a for a in achados
                       if any(norm_path(a["rota"].partition(" ")[2]) == p and m.upper() in ("*", a["rota"].partition(" ")[0])
                              for m, p in filtro)]

        cons_arq = valores["--consumidores"]
        if not cons_arq:
            for c in (contrato.parent / "api-consumers.yaml", Path("api-consumers.yaml")):
                if c.is_file():
                    cons_arq = str(c)
                    break
        mapa = carregar_consumidores(cons_arq)
        if mapa is not None:
            for a in achados:
                a["consumidores"] = consumidores_da_rota(mapa, a["rota"])
        return resultado(contrato, descricao_base, "oasdiff" if usar_oasdiff else "interno", achados, cons_arq,
                         opcoes["--json"])
    finally:
        if temp:
            git("worktree", "remove", "--force", str(temp / "wt"))
            shutil.rmtree(temp, ignore_errors=True)
            git("worktree", "prune")


def resultado(contrato, base, motor, achados, cons_arq, como_json, novo=False):
    quebras = [a for a in achados if a["nivel"] == "QUEBRA"]
    afetados = sorted({c for a in quebras for c in a.get("consumidores", [])})
    sem_mapa = sorted({a["rota"] for a in quebras if cons_arq and not a.get("consumidores")})
    status = "SEM QUEBRA" if not quebras else "QUEBRA"
    if como_json:
        print(json.dumps({"status": status, "contrato": str(contrato), "base": base, "motor": motor,
                          "contrato_novo": novo, "consumidores_arquivo": cons_arq, "achados": achados,
                          "consumidores_afetados": afetados, "rotas_sem_consumidores": sem_mapa},
                         ensure_ascii=False, indent=2))
    else:
        print(f"Contrato: {contrato}  Base: {base}  Motor: {motor}")
        if novo:
            print("Contrato não existe na base: contrato novo, nada a comparar.")
        for a in sorted(achados, key=lambda x: (x["nivel"] != "QUEBRA", x["rota"])):
            extra = f"  [consumidores: {', '.join(a['consumidores'])}]" if a.get("consumidores") else ""
            print(f"{a['nivel']}: {a['rota']}: {a['mensagem']}{extra}")
        if cons_arq:
            print(f"Consumidores afetados: {', '.join(afetados) or 'nenhum'}")
            for r in sem_mapa:
                print(f"AVISO: {r} quebra e não tem consumidores em {cons_arq}")
        print(status)
    return 1 if quebras else 0


if __name__ == "__main__":
    sys.exit(main())
