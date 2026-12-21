#!/usr/bin/env python3
"""Gate de contrato OpenAPI do sentinela (regras da skill design-api).

Uso: check-openapi.py <openapi.yaml|json>
Saída: 0 APROVADO (pode ter avisos) | 1 REPROVADO | 2 arquivo inválido

FALHA (bloqueia): versão != 3.x, sem paths, operação sem respostas ou sem 2xx,
operação sem segurança declarada (global ou na operação; `security: []` = pública explícita),
resposta de erro sem application/problem+json, coleção GET sem parâmetro de paginação.
AVISO: 201 sem header Location, body de objeto sem additionalProperties: false,
sem versão no path/servidor, limit sem maximum.
"""
import json
import re
import sys

METODOS = ("get", "post", "put", "patch", "delete")
PAGINACAO = {"limit", "page_size", "per_page", "cursor", "page", "offset", "after", "before", "next_cursor"}


def carregar(caminho):
    with open(caminho, encoding="utf-8") as f:
        texto = f.read()
    if caminho.endswith(".json"):
        return json.loads(texto)
    try:
        import yaml
    except ImportError:
        print("ERRO: PyYAML não instalado; converta para JSON ou instale pyyaml.")
        sys.exit(2)
    return yaml.safe_load(texto)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    try:
        spec = carregar(sys.argv[1])
    except Exception as e:  # noqa: BLE001 - arquivo ilegível ou YAML inválido (o tipo do erro do parser varia)
        print(f"ERRO: não foi possível ler o contrato: {e}")
        sys.exit(2)
    if not isinstance(spec, dict):
        print("ERRO: contrato não é um objeto.")
        sys.exit(2)

    falhas, avisos = [], []

    def resolver(obj, profundidade=0):
        if isinstance(obj, dict) and "$ref" in obj and profundidade < 20:
            ref = obj["$ref"]
            if not ref.startswith("#/"):
                return obj
            alvo = spec
            for parte in ref[2:].split("/"):
                alvo = alvo.get(parte.replace("~1", "/").replace("~0", "~"), {}) if isinstance(alvo, dict) else {}
            return resolver(alvo, profundidade + 1)
        return obj

    if not str(spec.get("openapi", "")).startswith("3."):
        falhas.append("campo 'openapi' ausente ou diferente de 3.x")
    paths = spec.get("paths") or {}
    if not paths:
        falhas.append("nenhum path definido")

    seguranca_global = spec.get("security")
    servidores = " ".join(s.get("url", "") for s in spec.get("servers", []) if isinstance(s, dict))
    if not re.search(r"/v\d+", servidores) and not any(re.match(r"^/v\d+(/|$)", p) for p in paths):
        avisos.append("sem versão no path ou em servers (ex.: /v1)")

    for path, item in paths.items():
        item = resolver(item) or {}
        params_path = [resolver(p) for p in item.get("parameters", [])]
        for metodo in METODOS:
            op = item.get(metodo)
            if not isinstance(op, dict):
                continue
            nome = f"{metodo.upper()} {path}"
            respostas = op.get("responses") or {}
            if not respostas:
                falhas.append(f"{nome}: sem respostas")
                continue
            codigos = [str(c) for c in respostas]
            if not any(c.startswith("2") for c in codigos):
                falhas.append(f"{nome}: nenhuma resposta 2xx")

            if "security" in op:
                if op["security"] == []:
                    avisos.append(f"{nome}: rota pública (security: []), confirme que é intencional")
            elif not seguranca_global:
                falhas.append(f"{nome}: segurança não declarada (defina security global ou na operação)")

            for codigo, resp in respostas.items():
                codigo = str(codigo)
                resp = resolver(resp) or {}
                if codigo.startswith(("4", "5")) or codigo == "default":
                    conteudo = resp.get("content") or {}
                    if "application/problem+json" not in conteudo:
                        falhas.append(f"{nome} {codigo}: erro sem application/problem+json (RFC 9457)")
                if codigo == "201" and "Location" not in (resp.get("headers") or {}):
                    avisos.append(f"{nome} 201: sem header Location")

            params = params_path + [resolver(p) for p in op.get("parameters", [])]
            nomes_query = {p.get("name") for p in params if isinstance(p, dict) and p.get("in") == "query"}
            for p in params:
                if isinstance(p, dict) and p.get("in") == "query" and p.get("name") in {"limit", "page_size", "per_page"}:
                    if "maximum" not in (resolver(p.get("schema")) or {}):
                        avisos.append(f"{nome}: parâmetro '{p.get('name')}' sem maximum")

            if metodo == "get" and not path.rstrip("/").endswith("}"):
                ok = resolver(respostas.get("200") or respostas.get(200) or {}) or {}
                schema = {}
                for tipo, mt in (ok.get("content") or {}).items():
                    if "json" in tipo:
                        schema = resolver((mt or {}).get("schema")) or {}
                        break
                props = schema.get("properties") or {}
                eh_colecao = schema.get("type") == "array" or any(
                    (resolver(v) or {}).get("type") == "array" for k, v in props.items() if k in {"items", "data", "results"}
                )
                if eh_colecao and not (nomes_query & PAGINACAO):
                    falhas.append(f"{nome}: coleção sem parâmetro de paginação ({', '.join(sorted(PAGINACAO))})")

            corpo = resolver(op.get("requestBody")) or {}
            for tipo, mt in (corpo.get("content") or {}).items():
                schema = resolver((mt or {}).get("schema")) or {}
                if schema.get("type") == "object" and schema.get("additionalProperties") is not False:
                    avisos.append(f"{nome}: body {tipo} sem additionalProperties: false (risco de mass assignment)")

    for a in avisos:
        print(f"AVISO: {a}")
    for f in falhas:
        print(f"FALHA: {f}")
    if falhas:
        print(f"REPROVADO: {len(falhas)} falha(s), {len(avisos)} aviso(s).")
        sys.exit(1)
    print(f"APROVADO: {len(avisos)} aviso(s).")


if __name__ == "__main__":
    main()
