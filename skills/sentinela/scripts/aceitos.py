#!/usr/bin/env python3
"""Achados aceitos pelo time em .sentinela/ignore.yml (formato em references/regras-comuns.md).

Entrada com `id` (id do catálogo, curinga permitido: `ops-*`) e `arquivo` (glob) também vale para os scripts
(varrer.py). Entrada só com `area` + `regra` é casada pelo agente, que entende o problema descrito.
  - id: back-013
    arquivo: app/legado/*.py
    motivo: "consulta interna, sem entrada externa"
    aceito_por: "nome"
    expira: 2027-03-31
`motivo` e `expira` são obrigatórios; entrada vencida ou inválida não aceita nada. CRITICAL nunca é aceito:
continua no relatório e reprovando, marcado "aceito pelo usuário".

Uso: aceitos.py validar | listar     (na raiz do projeto; requer PyYAML)
Saída: 0 ok | 1 entradas inválidas ou vencidas | 2 uso ou PyYAML ausente.
"""
import datetime
import fnmatch
import sys
from pathlib import Path

ARQUIVO = Path(".sentinela") / "ignore.yml"


def _data(valor):
    if isinstance(valor, datetime.date):
        return valor
    try:
        return datetime.date.fromisoformat(str(valor))
    except ValueError:
        return None


def carregar(arquivo=ARQUIVO, hoje=None):
    """Devolve (entradas, erros). Entrada: dict do YAML + _n (posição), _vencida, _valida."""
    hoje = hoje or datetime.date.today()
    if not Path(arquivo).is_file():
        return [], []
    try:
        import yaml
    except ImportError:
        return [], [f"{arquivo}: PyYAML ausente; aceites não aplicados (pip install pyyaml)"]
    try:
        dados = yaml.safe_load(Path(arquivo).read_text(encoding="utf-8")) or []
    except yaml.YAMLError as e:
        return [], [f"{arquivo}: YAML inválido ({e})"]
    if not isinstance(dados, list):
        return [], [f"{arquivo}: esperado uma lista de entradas"]
    entradas, erros = [], []
    for n, e in enumerate(dados, 1):
        if not isinstance(e, dict):
            erros.append(f"{arquivo} entrada {n}: não é um mapa")
            continue
        faltam = [c for c in ("arquivo", "motivo", "expira") if not e.get(c)]
        if not e.get("id") and not (e.get("area") and e.get("regra")):
            faltam.append("id (ou area + regra)")
        expira = _data(e.get("expira")) if e.get("expira") else None
        if e.get("expira") and not expira:
            faltam.append("expira em AAAA-MM-DD")
        if faltam:
            erros.append(f"{arquivo} entrada {n}: falta {', '.join(faltam)}")
        entradas.append({**e, "_n": n, "_valida": not faltam, "_vencida": bool(expira and expira < hoje),
                         "_expira": expira})
    return entradas, erros


def casa_caminho(padrao, caminho):
    caminho = caminho.removeprefix("./")
    padrao = str(padrao)
    return padrao in ("*", "**") or fnmatch.fnmatch(caminho, padrao) or fnmatch.fnmatch(caminho, padrao.rstrip("/") + "/*")


def filtrar(achados, entradas):
    """Separa (mantidos, aceitos) usando só entradas com `id`. CRITICAL fica em mantidos, marcado."""
    mantidos, aceitos = [], []
    for a in achados:
        e = next((x for x in entradas if x.get("id") and fnmatch.fnmatch(a["id"], str(x["id"]))
                  and casa_caminho(x["arquivo"], a["arquivo"])), None)
        if not e:
            mantidos.append(a)
        elif not e["_valida"] or e["_vencida"]:
            mantidos.append({**a, "aceite_vencido": f"ignore.yml entrada {e['_n']}"})
        elif a["sev"] == "CRITICAL":
            mantidos.append({**a, "aceito_pelo_usuario": str(e["motivo"])})
        else:
            aceitos.append({**a, "aceite": f"{e['motivo']} (ignore.yml entrada {e['_n']})"})
    return mantidos, aceitos


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("validar", "listar"):
        print(__doc__)
        return 2
    try:
        import yaml  # noqa: F401
    except ImportError:
        print("ERRO: PyYAML não instalado (pip install pyyaml).")
        return 2
    entradas, erros = carregar()
    if sys.argv[1] == "listar":
        for e in entradas:
            alvo = e.get("id") or f"{e.get('area')}: {e.get('regra')}"
            estado = " (VENCIDA)" if e["_vencida"] else "" if e["_valida"] else " (INVÁLIDA)"
            print(f"{alvo} {e.get('arquivo')} até {e.get('expira')}{estado}: {e.get('motivo')}")
    for msg in erros:
        print(f"ERRO: {msg}")
    vencidas = [e for e in entradas if e["_vencida"]]
    for e in vencidas:
        print(f"VENCIDA: {ARQUIVO} entrada {e['_n']}: {e.get('id') or e.get('regra')} venceu em {e['_expira']}")
    if sys.argv[1] == "validar":
        print(f"Entradas: {len(entradas)} ({len(vencidas)} vencidas), erros: {len(erros)}")
    return 1 if erros or vencidas else 0


if __name__ == "__main__":
    sys.exit(main())
