#!/usr/bin/env bash
# Hook PreToolUse (Bash) do sentinela: bloqueia comandos que acessam banco de dados
# enquanto o sentinela está ativo.
# Ativo quando: o subagente em execução é o sentinela (campo agent_type do hook), ou existe
# <projeto>/.sentinela/ativo criado há menos de 12 h (criado pelo agente/pipeline no início
# e removido no fim).
# SENTINELA_FORCE=1: sempre ativo (usado no Kiro, onde o hook já é exclusivo do agente sentinela).
# Liberar conscientemente numa sessão: exporte SENTINELA_ALLOW_DB=1 antes de abrir o Claude/Kiro.
# Saída 2 = bloqueia o comando e devolve o motivo (stderr) ao agente. Vale para Claude Code e Kiro.
set -u

[ "${SENTINELA_ALLOW_DB:-0}" = "1" ] && exit 0

input="$(cat)"

# Caminho rápido (a maioria das chamadas): sem SENTINELA_FORCE, sem subagente sentinela e sem .sentinela/
# acima do cwd, sai sem chamar jq nem python3. O cwd vem do payload por regex do bash; se ele tiver escape
# JSON (\" ou \\) o atalho não decide e segue o caminho completo.
rapido_inativo() {
  [ "${SENTINELA_FORCE:-0}" = "1" ] && return 1
  local re_agente='"(agent_type|subagent_type)"[[:space:]]*:[[:space:]]*"[^"]*sentinela'
  [[ $input =~ $re_agente ]] && return 1
  local re_cwd='"cwd"[[:space:]]*:[[:space:]]*"([^"\\]*)"' d
  [[ $input =~ $re_cwd ]] || return 1
  d="${BASH_REMATCH[1]}"
  [[ $d == /* ]] || return 1
  while [ -n "$d" ] && [ "$d" != "/" ]; do
    [ -d "$d/.sentinela" ] && return 1
    d="${d%/*}"
  done
  [ ! -d "/.sentinela" ]
}
rapido_inativo && exit 0

# Lê o payload com jq ou, na falta dele, com python3. Sem nenhum dos dois não dá para ler o
# payload: não bloqueia às cegas (o doctor.sh avisa).
campo() { # $1 = cmd | agent | cwd
  if command -v jq >/dev/null 2>&1; then
    case "$1" in
      cmd) jq -r '(.tool_input | if type == "string" then . else (.command // .cmd // empty) end) // empty' ;;
      agent) jq -r '.agent_type // .subagent_type // empty' ;;
      cwd) jq -r '.cwd // empty' ;;
    esac <<<"$input" 2>/dev/null
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c '
import json, sys
d = json.load(sys.stdin)
k = sys.argv[1]
if k == "cmd":
    t = d.get("tool_input")
    v = t if isinstance(t, str) else (t or {}).get("command") or (t or {}).get("cmd")
elif k == "agent":
    v = d.get("agent_type") or d.get("subagent_type")
else:
    v = d.get(k)
print(v or "")' "$1" <<<"$input" 2>/dev/null
  fi
}

cmd="$(campo cmd)"
[ -z "$cmd" ] && exit 0
agent="$(campo agent)"
cwd="$(campo cwd)"

ativo=0
[ "${SENTINELA_FORCE:-0}" = "1" ] && ativo=1
case "$agent" in *sentinela*) ativo=1 ;; esac

if [ "$ativo" = 0 ] && [ -n "$cwd" ]; then
  dir="$cwd"
  # mesma regra do _comum.py: o .sentinela/ mais próximo decide (subprojeto com o seu próprio, inativo, não
  # herda o ativo do projeto de fora); ativo vale por 12 h.
  while [ -n "$dir" ] && [ "$dir" != "/" ]; do
    if [ -d "$dir/.sentinela" ]; then
      marker="$dir/.sentinela/ativo"
      if [ -f "$marker" ]; then
        criado="$(head -c 20 "$marker" | tr -dc '0-9')"
        agora="$(date +%s)"
        if [ -n "$criado" ] && [ $((agora - criado)) -lt 43200 ]; then ativo=1; fi
      fi
      break
    fi
    dir="$(dirname "$dir")"
  done
fi
[ "$ativo" = 1 ] || exit 0

# Padrões (ERE, sem diferenciar maiúsculas). C = posição de comando: início ou após ; & | ( { ` $(
# com prefixos opcionais, repetíveis:
# - wrappers: sudo, env, exec, time, nice, nohup, timeout 5, xargs -n1, npx, uv run...
# - palavras do shell que abrem comando: if, then, do, else, elif, while, until, !
# - shell aninhado e eval: bash -c '...', sh -lc "...", eval "..." (a aspa de abertura conta como prefixo)
# - VAR=valor
# e, por fim, um caminho opcional antes do programa (/usr/bin/psql, ./node_modules/.bin/prisma).
# Assim "rg psql src" e "echo redis-cli" não bloqueiam.
Q="['\"]"
QE='\\?'"$Q" # aspa que pode vir escapada dentro de outra string: require(\"pg\")
CAMINHO="([^[:space:];&|'\"]*/)?"
C='(^|[;&|({`]|\$\()[[:space:]]*((sudo|env|exec|time|nohup|eval|npx|bunx|uvx|pnpm|yarn|uv[[:space:]]+run|poetry[[:space:]]+run|pipenv[[:space:]]+run|bundle[[:space:]]+exec|if|then|do|else|elif|while|until|!)[[:space:]]+|(nice|timeout|stdbuf|ionice|watch|xargs)[[:space:]]+(-[^[:space:]]+[[:space:]]+|[0-9][^[:space:]]*[[:space:]]+)*|(ba|z|da|k)?sh[[:space:]]+(-[A-Za-z]+[[:space:]]+)*|[A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+|'"$Q"')*'"$CAMINHO"
F="([[:space:];&|)}'\"]|$)"
CLIENTES='(psql|pg_dump|pg_dumpall|pg_restore|pg_ctl|pg_isready|createdb|dropdb|mysql|mysqldump|mysqladmin|mariadb|mongosh|mongo|mongodump|mongorestore|mongoimport|redis-cli|sqlite3|sqlcmd|cqlsh|clickhouse-client|influx|cockroach)'
DRIVERS_JS='(pg|postgres|mysql2?|mariadb|mongodb|mongoose|redis|ioredis|sqlite3|better-sqlite3|@prisma/client|knex|sequelize|typeorm|mssql|tedious|cassandra-driver|oracledb)'
DRIVERS_PY='(psycopg2?|asyncpg|pymysql|MySQLdb|mysql\.connector|pymongo|motor|redis|sqlalchemy|sqlite3|aiosqlite|cx_Oracle|oracledb|pyodbc|duckdb)'
# import do driver em Python, também no meio da lista (import os, redis); a aspa pode fechar o código do -c
IMPORT_PY="(from[[:space:]]+|import[[:space:]]+([A-Za-z0-9_.]+([[:space:]]+as[[:space:]]+[A-Za-z0-9_]+)?[[:space:]]*,[[:space:]]*)*)${DRIVERS_PY}([[:space:];,.'\"\\]|$)"
CARREGA_JS="((require|import)[[:space:]]*\([[:space:]]*${QE}${DRIVERS_JS}${QE}|(from|import)[[:space:]]+${QE}${DRIVERS_JS}${QE})"
CONECTA='(sqlite3\.connect|psycopg2?\.connect|asyncpg\.connect|create_engine|create_async_engine|MongoClient|redis\.Redis|StrictRedis|mysql\.connector|pymysql\.connect|PrismaClient|new[[:space:]]+(Pool|Client)\()'
padroes=(
  # clientes de banco (inclui sudo/su com opções, ex.: sudo -u postgres psql)
  "${C}${CLIENTES}${F}"
  # nome do cliente guardado em variável para chamar depois (P=psql; \$P)
  "(^|[;&|({[:space:]])[A-Za-z_][A-Za-z0-9_]*=${Q}?${CAMINHO}${CLIENTES}${F}"
  "${C}(sudo|su|runuser|doas)[[:space:]][^;&|]*[[:space:]]${CLIENTES}${F}"
  # migrações, seeds e sincronização de schema
  "${C}alembic[[:space:]]+(upgrade|downgrade|stamp)"
  "${C}(exec[[:space:]]+)?prisma[[:space:]]+(migrate|db[[:space:]]+(push|pull|seed|execute)|studio)"
  "${C}(python[0-9.]*[[:space:]]+)?(\./)?manage\.py[[:space:]]+(migrate|dbshell|loaddata|flush|sqlflush|createsuperuser)"
  "${C}(knex|sequelize(-cli)?|typeorm|drizzle-kit|mikro-orm|node-pg-migrate)[^;&|]*(migrat|seed|push|schema:sync|schema:drop|db:)"
  "${C}(rails|rake|bin/rails)[[:space:]]+db:"
  "${C}php[[:space:]]+artisan[[:space:]]+(migrate|db)"
  "${C}(flyway|liquibase|dbmate|goose|sqitch)${F}"
  "${C}migrate[[:space:]]+(-path|-database|-source)"
  "${C}atlas[[:space:]]+(schema|migrate)[[:space:]]+apply"
  "${C}sqlx[[:space:]]+(migrate|database)"
  "${C}diesel[[:space:]]+(migration|database)"
  "${C}(mvn|\./mvnw|gradle|\./gradlew)[^;&|]*(flyway:|liquibase:|flywayMigrate)"
  # containers de banco ou infraestrutura
  "${C}(docker|podman)[[:space:]]+(run|start|exec|create)[^;&|]*(postgres|postgis|timescale|mysql|mariadb|mongo|redis|valkey|cassandra|scylla|clickhouse|cockroach|neo4j|elasticsearch|opensearch|mssql|oracle)"
  "${C}(docker-compose|docker[[:space:]]+compose|podman-compose)[^;&|]*[[:space:]](up|run|start|exec)${F}"
  # clientes de rede apontando para URL de banco
  "${C}(curl|wget|nc|telnet|http)[^;&|]*(postgres(ql)?|mysql|mariadb|mongodb(\+srv)?|rediss?|mssql|sqlserver|clickhouse)://"
  # conexão aberta por código inline (python -c, node -e, ruby -e...)
  "${C}(python[0-9.]*|node|ruby|php|bun|deno)[[:space:]][^;&|]*-[ce][[:space:]].*${CONECTA}"
  # código inline que só carrega o driver (a conexão pode vir de variável de ambiente ou do default)
  "${C}(node|bun|deno)[[:space:]][^;&|]*-[ep][[:space:]].*${CARREGA_JS}"
  "${C}python[0-9.]*[[:space:]][^;&|]*-c[[:space:]].*${IMPORT_PY}"
  # here-string para o interpretador (python3 <<< 'import ...')
  "${C}python[0-9.]*[[:space:]][^;&|]*<<<.*(${IMPORT_PY}|${CONECTA})"
  "${C}(node|bun|deno)[[:space:]][^;&|]*<<<.*(${CARREGA_JS}|${CONECTA})"
)

# Código em várias linhas entregue ao interpretador: heredoc (python3 - <<EOF, cat <<EOF | python3) e -c/-e com
# a aspa aberta. O grep dos padrões acima é por linha e não liga o corpo ao interpretador. Só o corpo que o
# interpretador executa conta: "cat > repo.py <<EOF" e "python3 gerar.py <<EOF" escrevem ou passam dados.
INTERP='(python[0-9.]*|node|ruby|php|bun|deno)'
STDIN='([[:space:]]+-[^[:space:]<|;&]+)*([[:space:]]+-([[:space:]]+[^[:space:]<>|;&]+)*)?' # opções e "-", sem arquivo de script
REDIR='([[:space:]]*[0-9]*>>?(&[0-9]|[[:space:]]*[^[:space:]<>|;&]+))*[[:space:]]*'
RE_DOC="<<-?[[:space:]]*['\"]?([A-Za-z_][A-Za-z0-9_]*)"
RE_DOC_DIRETO="${C}${INTERP}${STDIN}${REDIR}<<-?[[:space:]]*['\"A-Za-z_]"
RE_DOC_PIPE="<<.*[|][[:space:]]*(([A-Za-z_]+[[:space:]]+)?run[[:space:]]+)?${CAMINHO}${INTERP}${STDIN}${REDIR}([|;&)]|$)"
RE_ASPA="${C}${INTERP}[[:space:]]([^;&|]*[[:space:]])?-[A-Za-z]*[cep][[:space:]]+['\"]"
codigo_em_linhas() { # imprime as linhas de $1 que um interpretador executa
  local linha fim="" emite=0 q="" resto t=$'\t'
  while IFS= read -r linha || [ -n "$linha" ]; do
    if [ -n "$fim" ]; then # dentro de um heredoc
      resto="$linha"
      while [ "${resto#"$t"}" != "$resto" ]; do resto="${resto#"$t"}"; done
      if [ "$resto" = "$fim" ]; then fim=""; elif [ "$emite" = 1 ]; then printf '%s\n' "$linha"; fi
      continue
    fi
    if [ -n "$q" ]; then # dentro da aspa do -c/-e
      printf '%s\n' "$linha"
      resto="${linha//\\$q/}"
      case "$resto" in *"$q"*) q="" ;; esac
      continue
    fi
    case "$linha" in
      *'<<'*)
        if [[ ${linha//<<</} =~ $RE_DOC ]]; then
          fim="${BASH_REMATCH[1]}"
          emite=0
          if [[ $linha =~ $RE_DOC_DIRETO ]] || [[ $linha =~ $RE_DOC_PIPE ]]; then emite=1; fi
          continue
        fi ;;
    esac
    if [[ $linha =~ $RE_ASPA ]]; then
      resto="${linha#*"${BASH_REMATCH[0]}"}"
      q="${BASH_REMATCH[0]}"; q="${q:$((${#q} - 1))}"
      printf '%s\n' "$resto"
      resto="${resto//\\$q/}"
      case "$resto" in *"$q"*) q="" ;; esac
    fi
  done <<<"$1"
}
codigo=""
case "$cmd" in *$'\n'*) codigo="$(codigo_em_linhas "$cmd")" ;; esac
CORPO="(^|[;:])[[:space:]]*${IMPORT_PY}|${CARREGA_JS}|${CONECTA}"

bloquear() { # $1 = padrão que casou
  # trilha de auditoria: .sentinela/audit.jsonl mais próximo do cwd (se existir)
  local dir="${cwd:-$PWD}"
  while [ -n "$dir" ] && [ "$dir" != "/" ]; do
    if [ -d "$dir/.sentinela" ]; then
      python3 "$(dirname "$0")/_comum.py" registrar "$dir/.sentinela" banco_bloqueado "$cmd" 2>/dev/null
      break
    fi
    dir="$(dirname "$dir")"
  done
  {
    echo "BLOQUEADO pelo sentinela: o comando acessa ou prepara acesso a banco de dados."
    echo "Regra: nunca acessar banco (nem de teste). Teste persistência com mocks/fakes do repositório ou da sessão/driver."
    echo "Se o resultado depende de banco real, registre como \"não validado (exige banco)\" e siga."
    echo "Padrão que casou: $1"
  } >&2
  exit 2
}

for p in "${padroes[@]}"; do
  if grep -qiE -- "$p" <<<"$cmd"; then bloquear "$p"; fi
done
if [ -n "$codigo" ] && grep -qiE -- "$CORPO" <<<"$codigo"; then bloquear "$CORPO"; fi
exit 0
