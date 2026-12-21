#!/usr/bin/env python3
"""Consistência das traduções: chaves faltando entre idiomas e chaves usadas no código sem tradução.

Uso: check-i18n.py <pasta de locales> [--base pt-BR] [--codigo src] [--json]
  <pasta de locales>  arquivos JSON por idioma (pt-BR.json, en.json) ou pastas por idioma (pt-BR/common.json);
                      em pastas, o nome do arquivo vira namespace (common:chave).
  --base              idioma de referência (padrão: pt-BR, pt, en, o primeiro que existir).
  --codigo            pasta onde procurar t("chave"), i18n.t('chave'), $t('chave'), <Trans i18nKey="chave">.

FALHA: chave da base ausente em outro idioma; chave usada no código ausente na base.
AVISO: chave só existe fora da base; valor vazio; valor igual ao da base em outro idioma (talvez não traduzido).
Saída: 0 aprovado | 1 reprovado | 2 erro.
"""
import json
import os
import re
import sys

USO = re.compile(r"""(?:\bt|\$t|i18n\.t|i18nKey=)\s*\(?\s*["'`]([\w.:-]+)["'`]""")
EXT_CODIGO = {".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".html"}
IGNORAR = {"node_modules", "dist", "build", ".next", "coverage", ".git"}


def achatar(obj, prefixo=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(achatar(v, f"{prefixo}.{k}" if prefixo else str(k)))
    else:
        out[prefixo] = obj
    return out


def carregar_locales(pasta):
    idiomas = {}
    for nome in sorted(os.listdir(pasta)):
        caminho = os.path.join(pasta, nome)
        if nome.endswith(".json") and os.path.isfile(caminho):
            with open(caminho, encoding="utf-8") as f:
                idiomas[nome[:-5]] = achatar(json.load(f))
        elif os.path.isdir(caminho):
            chaves = {}
            for arq in sorted(os.listdir(caminho)):
                if arq.endswith(".json"):
                    ns = arq[:-5]
                    with open(os.path.join(caminho, arq), encoding="utf-8") as f:
                        dados = json.load(f)
                    for k, v in achatar(dados).items():
                        chaves[f"{ns}:{k}"] = v
            if chaves:
                idiomas[nome] = chaves
    return idiomas


def usos_no_codigo(pasta):
    usos = {}
    for d, subdirs, nomes in os.walk(pasta):
        subdirs[:] = [s for s in subdirs if s not in IGNORAR]
        for n in nomes:
            if os.path.splitext(n)[1] not in EXT_CODIGO:
                continue
            caminho = os.path.join(d, n)
            with open(caminho, encoding="utf-8", errors="replace") as f:
                for i, linha in enumerate(f, 1):
                    for m in USO.finditer(linha):
                        usos.setdefault(m.group(1), f"{caminho}:{i}")
    return usos


def main():
    args = sys.argv[1:]
    base, codigo, como_json, pos = None, None, False, []
    while args:
        a = args.pop(0)
        if a in ("--base", "--codigo"):
            if not args:
                print(__doc__)
                return 2
            if a == "--base":
                base = args.pop(0)
            else:
                codigo = args.pop(0)
        elif a == "--json":
            como_json = True
        else:
            pos.append(a)
    if len(pos) != 1 or not os.path.isdir(pos[0]):
        print(__doc__ if len(pos) != 1 else f"ERRO: pasta de locales não encontrada: {pos[0]}")
        return 2
    try:
        idiomas = carregar_locales(pos[0])
    except (OSError, ValueError) as e:
        print(f"ERRO: locale inválido: {e}")
        return 2
    if not idiomas:
        print(f"ERRO: nenhum locale JSON em {pos[0]}")
        return 2
    base = base or next((b for b in ("pt-BR", "pt", "en") if b in idiomas), sorted(idiomas)[0])
    if base not in idiomas:
        print(f"ERRO: idioma base '{base}' não encontrado (há: {', '.join(sorted(idiomas))})")
        return 2

    falhas, avisos = [], []
    ref = idiomas[base]
    for idioma, chaves in sorted(idiomas.items()):
        if idioma == base:
            continue
        for k in sorted(set(ref) - set(chaves)):
            falhas.append(f"{idioma}: falta a chave '{k}'")
        for k in sorted(set(chaves) - set(ref)):
            avisos.append(f"{idioma}: chave '{k}' não existe em {base}")
        for k in sorted(set(chaves) & set(ref)):
            if isinstance(chaves[k], str) and chaves[k] == ref[k] and len(ref[k]) > 3:
                avisos.append(f"{idioma}: '{k}' igual ao {base} (não traduzido?)")
    for idioma, chaves in sorted(idiomas.items()):
        for k, v in sorted(chaves.items()):
            if v in ("", None):
                avisos.append(f"{idioma}: '{k}' vazio")
    if codigo:
        if not os.path.isdir(codigo):
            print(f"ERRO: pasta de código não encontrada: {codigo}")
            return 2
        ns_unico = {k.split(":", 1)[1]: k for k in ref if ":" in k}
        for k, onde in sorted(usos_no_codigo(codigo).items()):
            if k not in ref and k not in ns_unico:
                falhas.append(f"{onde}: chave '{k}' usada no código e ausente em {base}")

    if como_json:
        print(json.dumps({"base": base, "idiomas": sorted(idiomas), "falhas": falhas, "avisos": avisos},
                         ensure_ascii=False, indent=2))
    else:
        print(f"Base: {base}  Idiomas: {', '.join(sorted(idiomas))}  Chaves na base: {len(ref)}")
        for f in falhas:
            print(f"FALHA: {f}")
        for a in avisos[:50]:
            print(f"AVISO: {a}")
        print("REPROVADO" if falhas else "APROVADO")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
