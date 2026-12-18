#!/usr/bin/env python3
"""Converte achados do sentinela em SARIF 2.1.0 (code scanning do GitHub, GitLab, IDEs).

Uso: sarif.py <achados.json> [-o saida.sarif]
  achados.json: lista de {id, sev, arquivo, linha, mensagem} (saída de `varrer.py --json` ou o arquivo
  `.sentinela/auditorias/<data>.achados.json` que o agente grava). Itens com "aceite" são omitidos.
Sem -o, imprime na saída padrão. Saída: 0 ok | 2 erro.
"""
import json
import sys
from pathlib import Path

NIVEL = {"CRITICAL": "error", "HIGH": "error", "MEDIUM": "warning", "LOW": "note"}
SCORE = {"CRITICAL": "9.5", "HIGH": "7.5", "MEDIUM": "5.0", "LOW": "2.0"}
INFO = "https://github.com/leozxinho/agent-sentinela"


def gerar(achados, catalogo=None):
    """achados: lista de dicts; catalogo: {id: {verificacao, detectar, tema}} para descrever as regras."""
    catalogo = catalogo or {}
    regras, indice, resultados = [], {}, []
    for a in achados:
        if a.get("aceite"):
            continue
        sev = str(a.get("sev", "MEDIUM")).upper()
        rid = str(a.get("id") or "sentinela")
        if rid not in indice:
            c = catalogo.get(rid, {})
            indice[rid] = len(regras)
            regras.append({
                "id": rid,
                "name": rid,
                "shortDescription": {"text": c.get("verificacao") or a.get("mensagem") or rid},
                "help": {"text": f"Como detectar: {c['detectar']}" if c.get("detectar") else "Ver relatório do sentinela."},
                "defaultConfiguration": {"level": NIVEL.get(sev, "warning")},
                "properties": {"security-severity": SCORE.get(sev, "5.0"), "tags": [c.get("tema", "sentinela")]},
            })
        local = {"physicalLocation": {"artifactLocation": {"uri": str(a.get("arquivo", "")).removeprefix("./")}}}
        if int(a.get("linha") or 0) > 0:
            local["physicalLocation"]["region"] = {"startLine": int(a["linha"])}
        resultados.append({
            "ruleId": rid,
            "ruleIndex": indice[rid],
            "level": NIVEL.get(sev, "warning"),
            "message": {"text": a.get("mensagem") or rid},
            "locations": [local],
            "partialFingerprints": {"sentinela/v1": f"{rid}:{a.get('arquivo')}:{a.get('trecho', a.get('linha'))}"},
        })
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "sentinela", "informationUri": INFO, "rules": regras}},
                  "results": resultados}],
    }


def main():
    args = sys.argv[1:]
    saida = None
    if "-o" in args:
        i = args.index("-o")
        if i + 1 >= len(args):
            print(__doc__)
            return 2
        saida = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        achados = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"ERRO: não foi possível ler {args[0]}: {e}")
        return 2
    if isinstance(achados, dict):
        achados = achados.get("achados", [])
    texto = json.dumps(gerar(achados), ensure_ascii=False, indent=2)
    if saida:
        Path(saida).write_text(texto + "\n", encoding="utf-8")
    else:
        print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
