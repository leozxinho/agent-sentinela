#!/usr/bin/env bash
# Instala o sentinela no Kiro (CLI e IDE): skills em <kiro>/skills/, agente em <kiro>/agents/sentinela.json e
# steering (persona de mentor + verificação de impacto) em <kiro>/steering/sentinela.md.
# --sem-steering: não instala o steering (e remove um instalado antes).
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
SEM_STEERING=0
while [ $# -gt 0 ]; do
  case "$1" in
    --workspace) DEST="$(cd "${2:?informe a pasta do projeto}" && pwd)/.kiro"; shift 2 ;;
    --uninstall) ACAO=uninstall; shift ;;
    --sem-steering) SEM_STEERING=1; shift ;;
    *) echo "opção desconhecida: $1" >&2; exit 2 ;;
  esac
done
command -v python3 >/dev/null || { echo "ERRO: python3 é necessário" >&2; exit 1; }
BK="$DEST/backups/sentinela-$(date +%Y%m%d-%H%M%S)"

backup() {
  if [ -e "$1" ]; then mkdir -p "$BK/$2" && cp -R "$1" "$BK/$2/" && echo "backup: $BK/$2/$(basename "$1")"; fi
}

# Marcador de instalação sem os hooks do plugin: só nela 'estado.py aprovar --nao-verificada' é aceito.
MARCA_SEM_HOOKS="$HOME/.sentinela/sem-hooks"
marcar_sem_hooks() {
  mkdir -p "$(dirname "$MARCA_SEM_HOOKS")"
  grep -qx "$1" "$MARCA_SEM_HOOKS" 2>/dev/null || echo "$1" >> "$MARCA_SEM_HOOKS"
}
desmarcar_sem_hooks() {
  [ -f "$MARCA_SEM_HOOKS" ] || return 0
  grep -vx "$1" "$MARCA_SEM_HOOKS" > "$MARCA_SEM_HOOKS.tmp" || true
  mv "$MARCA_SEM_HOOKS.tmp" "$MARCA_SEM_HOOKS"
  [ -s "$MARCA_SEM_HOOKS" ] || rm -f "$MARCA_SEM_HOOKS"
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
  if [ -f "$DEST/steering/sentinela.md" ]; then
    backup "$DEST/steering/sentinela.md" steering && rm -f "$DEST/steering/sentinela.md" && echo "removido: steering sentinela"
  fi
  desmarcar_sem_hooks install-kiro.sh
  exit 0
fi

mkdir -p "$DEST/skills" "$DEST/agents"
for skill in "$DIR"/skills/*/; do
  name="$(basename "$skill")"
  backup "$DEST/skills/$name" skills
  rm -rf "$DEST/skills/$name"
  cp -R "$skill" "$DEST/skills/$name"
  find "$DEST/skills/$name" -type d -exec chmod 755 {} + -o -type f -exec chmod 644 {} +
  [ -d "$DEST/skills/$name/scripts" ] && chmod 755 "$DEST/skills/$name"/scripts/*
  echo "skill:  $name"
done

backup "$DEST/agents/sentinela.json" agents
backup "$DEST/steering/sentinela.md" steering
if [ "$SEM_STEERING" = 1 ]; then rm -f "$DEST/steering/sentinela.md"; fi
DEST="$DEST" DIR="$DIR" SEM_STEERING="$SEM_STEERING" python3 - <<'PY'
import json, os, re

dest, src = os.environ["DEST"], os.environ["DIR"]
com_steering = os.environ["SEM_STEERING"] != "1"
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
description: "Atalho do sentinela no Kiro. Primeiro o usuário escolhe as áreas (Engenheiro, Arquiteto, Backend, Frontend, UI/UX, QA, DevOps). Sem flag faz auditoria completa do projeto; --diff [base] audita só as mudanças; --fix corrige CRITICAL/HIGH; --dev <feature> cria uma feature pelo pipeline com gates. Use só quando o usuário digitar /sentinela."
---

Execute o sentinela **nesta conversa** com o pedido que veio depois de `/sentinela` (vazio = auditoria completa).

1. Pasta de scripts (`$S`): `{scripts}`.
2. Áreas: se o pedido não tiver `--papeis=<ids>` nem `--todos`, mostre a saída de `python3 {os.path.join(scripts, "papeis.py")} lista` (lista numerada: Engenheiro de software, Arquiteto, Backend, Frontend, UI/UX, QA, DevOps) e **espere** a resposta com os números. Depois `papeis.py resolver "<resposta>"` e `papeis.py salvar "<resposta>"`, e mostre numa linha as áreas e etapas escolhidas.
3. Leia as instruções do agente em `{os.path.join(dest, "agents", "sentinela.json")}` (campo `prompt`) e siga-as integralmente com a linha `Papéis: <ids resolvidos>`: Preparação, regras, escolha de modo, ordem das etapas e relatório.
4. Aviso ao usuário, uma vez: fora do agente sentinela o hook de bloqueio de banco **não** está ativo; a regra de nunca acessar banco continua valendo. Para o bloqueio automático, use o agente: `kiro-cli chat --agent sentinela`.
""")

# 3. Agente JSON (formato Kiro CLI 2.x; no CLI V3 / IDE 1.0 rode /upgrade-agent)
fm, corpo = split(open(os.path.join(src, "agents", "sentinela.md"), encoding="utf-8").read())
preambulo = f"""# Execução no Kiro
- Pasta de scripts do sentinela (`$S`): `{scripts}`. Referências: `$S/../references/`. Ignore o passo "Localize o sentinela".
- "Carregar a skill X" = usar a skill X disponível nos recursos deste agente (ou ler `{skills}/X/SKILL.md`). Ignore menções à ferramenta Skill, à ferramenta Agent, a subagentes e ao prefixo `sentinela:` de plugin.
- O hook preToolUse deste agente bloqueia comandos de banco em `execute_bash`; comando bloqueado: não contorne, registre "não validado (exige banco)".
- Ao pedir aprovação do usuário (modo --dev), pare e espere a resposta. O hook userPromptSubmit registra a resposta para `estado.py aprovar`; o hook preToolUse em `fs_write` bloqueia escrita de código nas etapas 1 a 3.

"""
# 4. Steering (persona de mentor + verificação de impacto), com o caminho dos scripts preenchido
steering = os.path.join(dest, "steering", "sentinela.md")
if com_steering:
    os.makedirs(os.path.dirname(steering), exist_ok=True)
    texto = open(os.path.join(src, "skills", "sentinela", "references", "steering.md"), encoding="utf-8").read().replace("{{SCRIPTS}}", scripts)
    open(steering, "w", encoding="utf-8").write(texto)
    print(f"steering: {steering}")

hook = f"SENTINELA_FORCE=1 '{os.path.join(scripts, 'block-db.sh')}'"
guarda = f"python3 '{os.path.join(scripts, 'guard-escrita.py')}'"
agente = {
    "name": "sentinela",
    "description": campo(fm, "description"),
    "prompt": preambulo + corpo.strip() + "\n",
    "mcpServers": {},
    "tools": ["read", "write", "shell", "grep", "glob", "thinking", "todo"],
    "toolAliases": {},
    "allowedTools": ["read", "grep", "glob", "thinking", "todo"],
    "resources": [f"skill://{skills}/*/SKILL.md"] + ([f"file://{steering}"] if com_steering else []),
    "hooks": {
        "preToolUse": [
            {"matcher": "execute_bash", "command": hook, "timeout_ms": 10000},
            {"matcher": "fs_write", "command": guarda, "timeout_ms": 10000},
            {"matcher": "execute_bash", "command": guarda, "timeout_ms": 10000},
        ],
        "userPromptSubmit": [{"command": f"python3 '{os.path.join(scripts, 'estado.py')}' hook-turno", "timeout_ms": 10000}],
    },
    "toolsSettings": {},
    "includeMcpJson": False,
    "model": None,
}
caminho = os.path.join(dest, "agents", "sentinela.json")
json.dump(agente, open(caminho, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"agente: {caminho}")
PY

# o atalho /sentinela do Kiro roda na conversa atual, sem os hooks do agente
marcar_sem_hooks install-kiro.sh

if command -v kiro-cli >/dev/null 2>&1; then
  kiro-cli agent validate --path "$DEST/agents/sentinela.json" || echo "Aviso: validação do kiro-cli falhou (veja acima)."
fi
echo "Pronto. Use: kiro-cli chat --agent sentinela   (ou /sentinela dentro de qualquer chat)"
