#!/usr/bin/env bash
# Instala o sentinela no Kiro (CLI e IDE): skills em <kiro>/skills/ e agente em <kiro>/agents/sentinela.json.
#
# Uso:
#   ./install-kiro.sh                       global (~/.kiro)
#   ./install-kiro.sh --workspace <projeto> só no projeto (<projeto>/.kiro)
#   ./install-kiro.sh --uninstall [--workspace <projeto>]
#
# Diferenças em relação ao Claude Code:
# - Não há plugin: o hook de bloqueio de banco fica dentro do agente (preToolUse em execute_bash)
#   e só age quando o agente sentinela está em uso.
# - Frontmatter das skills reduzido a name/description (o que o Kiro exige).
# - O atalho /sentinela roda o fluxo na conversa atual; para auditoria isolada, troque para o agente sentinela.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="${KIRO_HOME:-$HOME/.kiro}"
ACAO=install
while [ $# -gt 0 ]; do
  case "$1" in
    --workspace) DEST="$(cd "${2:?informe a pasta do projeto}" && pwd)/.kiro"; shift 2 ;;
    --uninstall) ACAO=uninstall; shift ;;
    *) echo "opção desconhecida: $1" >&2; exit 2 ;;
  esac
done
command -v python3 >/dev/null || { echo "ERRO: python3 é necessário" >&2; exit 1; }
BK="$DEST/backups/sentinela-$(date +%Y%m%d-%H%M%S)"

backup() {
  if [ -e "$1" ]; then mkdir -p "$BK/$2" && cp -r "$1" "$BK/$2/" && echo "backup: $BK/$2/$(basename "$1")"; fi
}

if [ "$ACAO" = uninstall ]; then
  for skill in "$DIR"/skills/*/; do
    name="$(basename "$skill")"
    [ -d "$DEST/skills/$name" ] || continue
    backup "$DEST/skills/$name" skills && rm -rf "$DEST/skills/$name" && echo "removida: skill $name"
  done
  if [ -f "$DEST/agents/sentinela.json" ]; then
    backup "$DEST/agents/sentinela.json" agents && rm -f "$DEST/agents/sentinela.json" && echo "removido: agente sentinela"
  fi
  exit 0
fi

mkdir -p "$DEST/skills" "$DEST/agents"
for skill in "$DIR"/skills/*/; do
  name="$(basename "$skill")"
  backup "$DEST/skills/$name" skills
  rm -rf "$DEST/skills/$name"
  cp -r "$skill" "$DEST/skills/$name"
  find "$DEST/skills/$name" -type d -exec chmod 755 {} + -o -type f -exec chmod 644 {} +
  [ -d "$DEST/skills/$name/scripts" ] && chmod 755 "$DEST/skills/$name"/scripts/*
  echo "skill:  $name"
done

backup "$DEST/agents/sentinela.json" agents
DEST="$DEST" DIR="$DIR" python3 - <<'PY'
import json, os, re

dest, src = os.environ["DEST"], os.environ["DIR"]
skills = os.path.join(dest, "skills")
scripts = os.path.join(skills, "sentinela", "scripts")

def split(texto):
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", texto, re.S)
    return (m.group(1), m.group(2)) if m else ("", texto)

def campo(fm, chave):
    m = re.search(rf"^{chave}:\s*(.*)$", fm, re.M)
    return m.group(1).strip().strip('"') if m else ""

# 1. Frontmatter só com name/description (exigência do Kiro)
for nome in sorted(os.listdir(skills)):
    p = os.path.join(skills, nome, "SKILL.md")
    if not os.path.isfile(p) or not os.path.isdir(os.path.join(src, "skills", nome)):
        continue
    fm, corpo = split(open(p, encoding="utf-8").read())
    desc = campo(fm, "description")[:1024]
    open(p, "w", encoding="utf-8").write(f"---\nname: {nome}\ndescription: {json.dumps(desc, ensure_ascii=False)}\n---\n{corpo}")

# 2. Atalho /sentinela para o Kiro (roda o agente na conversa atual)
open(os.path.join(skills, "sentinela", "SKILL.md"), "w", encoding="utf-8").write(f"""---
name: sentinela
description: "Atalho do sentinela no Kiro. Sem flag faz auditoria completa do projeto; --diff [base] audita só as mudanças; --fix corrige CRITICAL/HIGH; --dev <feature> cria uma feature pelo pipeline com gates. Use só quando o usuário digitar /sentinela."
---

Execute o sentinela **nesta conversa** com o pedido que veio depois de `/sentinela` (vazio = auditoria completa).

1. Leia as instruções do agente em `{os.path.join(dest, "agents", "sentinela.json")}` (campo `prompt`) e siga-as integralmente: Preparação, regras, escolha de modo, ordem das etapas e relatório.
2. Pasta de scripts (`$S`): `{scripts}`.
3. Aviso ao usuário, uma vez: fora do agente sentinela o hook de bloqueio de banco **não** está ativo; a regra de nunca acessar banco continua valendo. Para o bloqueio automático, use o agente: `kiro-cli chat --agent sentinela`.
""")

# 3. Agente JSON (formato Kiro CLI 2.x; no CLI V3 / IDE 1.0 rode /upgrade-agent)
fm, corpo = split(open(os.path.join(src, "agents", "sentinela.md"), encoding="utf-8").read())
preambulo = f"""# Execução no Kiro
- Pasta de scripts do sentinela (`$S`): `{scripts}`. Referências: `$S/../references/`. Ignore o passo "Localize o sentinela".
- "Carregar a skill X" = usar a skill X disponível nos recursos deste agente (ou ler `{skills}/X/SKILL.md`). Ignore menções à ferramenta Skill, à ferramenta Agent, a subagentes e ao prefixo `sentinela:` de plugin.
- O hook preToolUse deste agente bloqueia comandos de banco em `execute_bash`; comando bloqueado: não contorne, registre "não validado (exige banco)".
- Ao pedir aprovação do usuário (modo --dev), pare e espere a resposta.

"""
hook = f"SENTINELA_FORCE=1 '{os.path.join(scripts, 'block-db.sh')}'"
agente = {
    "name": "sentinela",
    "description": campo(fm, "description"),
    "prompt": preambulo + corpo.strip() + "\n",
    "mcpServers": {},
    "tools": ["read", "write", "shell", "grep", "glob", "thinking", "todo"],
    "toolAliases": {},
    "allowedTools": ["read", "grep", "glob", "thinking", "todo"],
    "resources": [f"skill://{skills}/*/SKILL.md"],
    "hooks": {"preToolUse": [{"matcher": "execute_bash", "command": hook, "timeout_ms": 10000}]},
    "toolsSettings": {},
    "includeMcpJson": False,
    "model": None,
}
caminho = os.path.join(dest, "agents", "sentinela.json")
json.dump(agente, open(caminho, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"agente: {caminho}")
PY

if command -v kiro-cli >/dev/null 2>&1; then
  kiro-cli agent validate --path "$DEST/agents/sentinela.json" || echo "Aviso: validação do kiro-cli falhou (veja acima)."
fi
echo "Pronto. Use: kiro-cli chat --agent sentinela   (ou /sentinela dentro de qualquer chat)"
