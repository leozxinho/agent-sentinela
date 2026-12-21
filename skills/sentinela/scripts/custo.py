#!/usr/bin/env python3
"""Consumo de tokens das execuções do agente sentinela, lido dos transcritos locais do Claude Code (sem rede,
sem API). Serve para medir se uma mudança no agente reduziu o gasto.

Uso (na raiz do projeto auditado):
  custo.py [--ultimas N]             as N execuções mais recentes do sentinela neste projeto (padrão 3)
  custo.py <transcrito.jsonl> [...]  transcritos específicos (subagents/agent-*.jsonl)

Por execução: turnos, contexto no 1º turno (base fixa relida a cada turno), pico, total relido de cache,
gravado em cache, saída do modelo e os resultados de ferramenta que mais pesaram (tamanho x turnos em que
ficaram no contexto, em tokens aproximados de 3,5 caracteres). Saída: 0 | 2 nenhum transcrito encontrado.
"""
import json
import re
import sys
from pathlib import Path

PROJETOS = Path.home() / ".claude" / "projects"


def transcritos_do_projeto(raiz):
    pasta = PROJETOS / re.sub(r"[^A-Za-z0-9]", "-", str(Path(raiz).resolve()))
    out = []
    for arq in pasta.glob("*/subagents/agent-*.jsonl"):
        try:
            meta = json.loads(arq.with_suffix(".meta.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if "sentinela" in str(meta.get("agentType") or ""):
            out.append(arq)
    return sorted(out, key=lambda p: p.stat().st_mtime, reverse=True)


def analisar(caminho):
    contexto, resultados, pendentes, tot = [], [], {}, {"lido": 0, "gravado": 0, "saida": 0}
    with open(caminho, encoding="utf-8") as f:
        linhas = f.readlines()
    for linha in linhas:
        try:
            ev = json.loads(linha)
        except ValueError:
            continue
        msg = ev.get("message") or {}
        conteudo = msg.get("content") if isinstance(msg.get("content"), list) else []
        if ev.get("type") == "assistant" and msg.get("usage"):
            u = msg["usage"]
            contexto.append((u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
                            + (u.get("cache_creation_input_tokens") or 0))
            tot["lido"] += u.get("cache_read_input_tokens") or 0
            tot["gravado"] += u.get("cache_creation_input_tokens") or 0
            tot["saida"] += u.get("output_tokens") or 0
            for c in conteudo:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    ent = c.get("input") or {}
                    desc = ent.get("command") or ent.get("file_path") or ent.get("skill") or ent.get("pattern") or ""
                    pendentes[c.get("id")] = (len(contexto), f"{c.get('name')}: {str(desc)[:80]}".replace("\n", " "))
        elif ev.get("type") == "user":
            for c in conteudo:
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    r = c.get("content")
                    n = len(r) if isinstance(r, str) else len(json.dumps(r, ensure_ascii=False))
                    turno, desc = pendentes.get(c.get("tool_use_id"), (0, "?"))
                    resultados.append((turno, n, desc))
    turnos = len(contexto)
    pesos = sorted(((n / 3.5) * (turnos - t), t, n, d) for t, n, d in resultados)[::-1]
    return {"turnos": turnos, "base": contexto[0] if contexto else 0, "pico": max(contexto, default=0), **tot,
            "resultados": sum(p[0] for p in pesos), "maiores": pesos[:5]}


def main():
    args = sys.argv[1:]
    ultimas = 3
    if "--ultimas" in args:
        i = args.index("--ultimas")
        try:
            ultimas = int(args[i + 1])
        except (IndexError, ValueError):
            print(__doc__)
            return 2
        args = args[:i] + args[i + 2:]
    if any(a.startswith("-") for a in args):
        print(__doc__)
        return 2
    arquivos = [Path(a) for a in args] or transcritos_do_projeto(".")[:ultimas]
    if not arquivos:
        print(f"Nenhuma execução do sentinela encontrada para este projeto em {PROJETOS}.")
        return 2
    for arq in arquivos:
        r = analisar(arq)
        relido = r["lido"] or 1
        print(f"== {arq.name}")
        print(f"turnos {r['turnos']} · base {r['base']:,} (x{r['turnos']} = {r['base'] * r['turnos'] * 100 // relido}% "
              f"do relido) · pico {r['pico']:,} · relido {r['lido']:,} · gravado {r['gravado']:,} · "
              f"saída {r['saida']:,}")
        print(f"resultados de ferramenta: ~{int(r['resultados']):,} tokens relidos "
              f"({int(r['resultados']) * 100 // relido}% do relido); os que mais pesaram:")
        for peso, turno, n, desc in r["maiores"]:
            print(f"  ~{int(peso):>9,}  turno {turno:>2}  {n:>7,} car  {desc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
