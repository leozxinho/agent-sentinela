#!/usr/bin/env python3
"""Valores visuais soltos fora dos tokens do design system (cores e medidas).

Uso: check-design-tokens.py [pasta ...] [--max N] [--json]
  pasta   onde procurar (padrão: src, app, components, pages, styles que existirem; senão .)
  --max   quantidade tolerada antes de reprovar (padrão 0)

Procura em .css .scss .sass .less .js .jsx .ts .tsx .vue .svelte .html:
- cores literais: #abc, #aabbcc(dd), rgb()/rgba()/hsl()/hsla();
- medidas em px soltas em margin, padding, gap, font-size, border-radius, top/left/right/bottom, width/height;
- valores arbitrários do Tailwind: bg-[#123456], p-[13px], text-[15px].
Ignora arquivos de tokens/tema (tokens*, theme*, variables*, *.tokens.*, tailwind.config*, design-system/),
testes, stories, node_modules, dist, build, .next, coverage, *.min.*, e linhas com `sentinela: ignore-token`.
Valores 0, 1px (bordas finas) e 100% não contam.

Saída: 0 dentro do limite | 1 acima do limite | 2 erro de uso.
"""
import json
import os
import re
import sys
from collections import Counter

EXTENSOES = {".css", ".scss", ".sass", ".less", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".html"}
PASTAS_IGNORADAS = {"node_modules", "dist", "build", ".next", ".nuxt", "coverage", ".git", ".sentinela", "vendor",
                    "__tests__", "storybook-static", "design-system", "tokens", "theme"}
ARQ_TOKENS = re.compile(r"(^|[./_-])(tokens?|theme|themes|variables|vars|palette|colors)([./_-]|$)|tailwind\.config|\.min\.",
                        re.I)
ARQ_TESTE = re.compile(r"\.(test|spec|stories)\.[jt]sx?$|(^|/)tests?/", re.I)
COR = re.compile(r"(?<![\w&\[-])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|\b(?:rgba?|hsla?)\(\s*\d")
PROP_MEDIDA = (r"(?:margin|padding|gap|font-size|fontSize|border-radius|borderRadius|top|left|right|bottom|"
               r"width|height|line-height|lineHeight|letter-spacing|letterSpacing)(?:-\w+|[A-Z]\w*)?")
MEDIDA = re.compile(PROP_MEDIDA + r"\s*[:=]\s*[\"'`{]?\s*([^;\"'`}\n]*?\b(\d+(?:\.\d+)?)px\b)")
TAILWIND = re.compile(r"\b[a-z-]+-\[(#[0-9a-fA-F]{3,8}|\d+(?:\.\d+)?(?:px|rem))\]")


def pastas_padrao():
    existentes = [p for p in ("src", "app", "components", "pages", "styles") if os.path.isdir(p)]
    return existentes or ["."]


def arquivos(raizes):
    for raiz in raizes:
        if os.path.isfile(raiz):
            yield raiz
            continue
        for d, subdirs, nomes in os.walk(raiz):
            subdirs[:] = [s for s in subdirs if s not in PASTAS_IGNORADAS and not s.startswith(".")]
            for n in nomes:
                caminho = os.path.join(d, n)
                if os.path.splitext(n)[1] in EXTENSOES and not ARQ_TOKENS.search(n) and not ARQ_TESTE.search(caminho):
                    yield caminho


def analisar(caminho):
    achados = []
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            linhas = f.read().splitlines()
    except OSError:
        return achados
    for i, linha in enumerate(linhas, 1):
        if "sentinela: ignore-token" in linha or len(linha) > 2000:
            continue
        for m in COR.finditer(linha):
            achados.append({"arquivo": caminho, "linha": i, "tipo": "cor", "valor": m.group(0).rstrip("( ")})
        for m in MEDIDA.finditer(linha):
            if m.group(2) not in ("0", "1"):
                achados.append({"arquivo": caminho, "linha": i, "tipo": "medida", "valor": f"{m.group(2)}px"})
        for m in TAILWIND.finditer(linha):
            achados.append({"arquivo": caminho, "linha": i, "tipo": "tailwind-arbitrario", "valor": m.group(0)})
    return achados


def main():
    args = sys.argv[1:]
    maximo, como_json, raizes = 0, False, []
    while args:
        a = args.pop(0)
        if a == "--max":
            if not args or not args[0].isdigit():
                print(__doc__)
                return 2
            maximo = int(args.pop(0))
        elif a == "--json":
            como_json = True
        elif a.startswith("-"):
            print(__doc__)
            return 2
        else:
            raizes.append(a)
    raizes = raizes or pastas_padrao()
    for r in raizes:
        if not os.path.exists(r):
            print(f"ERRO: caminho não encontrado: {r}")
            return 2
    achados = [a for c in arquivos(raizes) for a in analisar(c)]
    reprovado = len(achados) > maximo
    if como_json:
        print(json.dumps({"total": len(achados), "max": maximo, "reprovado": reprovado, "achados": achados},
                         ensure_ascii=False, indent=2))
    else:
        print(f"Pastas: {' '.join(raizes)}  Valores fora dos tokens: {len(achados)} (limite {maximo})")
        for a in achados[:60]:
            print(f"{a['arquivo']}:{a['linha']}: {a['tipo']} {a['valor']}")
        if len(achados) > 60:
            print(f"... e mais {len(achados) - 60}")
        frequentes = Counter(a["valor"].lower() for a in achados).most_common(5)
        if frequentes:
            print("Mais repetidos (candidatos a token): " + ", ".join(f"{v} ({n}x)" for v, n in frequentes))
        print("REPROVADO" if reprovado else "APROVADO")
    return 1 if reprovado else 0


if __name__ == "__main__":
    sys.exit(main())
