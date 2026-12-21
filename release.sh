#!/usr/bin/env bash
# Prepara uma versão do sentinela: atualiza plugin.json, marketplace.json, o CHANGELOG e as tags citadas nos
# exemplos, e roda o teste de consistência. NÃO commita, NÃO cria tag e NÃO envia nada: imprime os comandos.
#
# Uso: ./release.sh 2.9.0
# Antes: escreva as mudanças no topo do CHANGELOG.md sob "## Não lançado"; o script troca o título pela versão.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

nova="${1:-}"
if ! [[ "$nova" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Uso: ./release.sh X.Y.Z" >&2
  exit 2
fi
atual="$(python3 -c 'import json; print(json.load(open(".claude-plugin/plugin.json"))["version"])')"
maior="$(printf '%s\n%s\n' "$atual" "$nova" | sort -V | tail -1)"
if [ "$nova" = "$atual" ] || [ "$maior" != "$nova" ]; then
  echo "RECUSADO: $nova precisa ser maior que a versão atual ($atual)." >&2
  exit 1
fi
if ! grep -q '^## Não lançado$' CHANGELOG.md; then
  echo "RECUSADO: escreva as mudanças no CHANGELOG.md sob '## Não lançado' antes de lançar." >&2
  exit 1
fi
if [ -z "$(sed -n '/^## Não lançado$/,/^## [0-9]/{/^## /d;/^[[:space:]]*$/d;p}' CHANGELOG.md)" ]; then
  echo "RECUSADO: a seção '## Não lançado' do CHANGELOG.md está vazia." >&2
  exit 1
fi

python3 - "$atual" "$nova" <<'PY'
import json
import re
import sys

atual, nova = sys.argv[1], sys.argv[2]
for arq in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
    texto = open(arq, encoding="utf-8").read()  # troca só o número: a formatação do arquivo fica como está
    novo = re.sub(rf'("version"\s*:\s*"){re.escape(atual)}"', rf'\g<1>{nova}"', texto)
    json.loads(novo)
    open(arq, "w", encoding="utf-8").write(novo)
texto = open("CHANGELOG.md", encoding="utf-8").read()
open("CHANGELOG.md", "w", encoding="utf-8").write(texto.replace("## Não lançado\n", f"## {nova}\n", 1))
for arq in ("README.md", "examples/ci-sem-ia.yml", ".pre-commit-hooks.yaml"):
    texto = open(arq, encoding="utf-8").read()
    open(arq, "w", encoding="utf-8").write(re.sub(rf"\bv{re.escape(atual)}\b", f"v{nova}", texto))
PY

if [ -f tests/test_repo.py ] && python3 -c 'import pytest' 2>/dev/null; then
  python3 -m pytest -q -p no:cacheprovider tests/test_repo.py
fi
echo
echo "Versão $atual -> $nova preparada. Revise com 'git diff' e, se estiver certo:"
echo "  git commit -am \"chore: versão $nova\""
echo "  git tag -a v$nova -m \"sentinela $nova\""
echo "  git push origin main v$nova"
