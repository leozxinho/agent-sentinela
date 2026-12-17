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
command -v jq >/dev/null 2>&1 || exit 0   # sem jq não dá para ler o payload; não bloqueia às cegas

cmd="$(jq -r '(.tool_input | if type == "string" then . else (.command // .cmd // empty) end) // empty' <<<"$input" 2>/dev/null)"
[ -z "$cmd" ] && exit 0
agent="$(jq -r '.agent_type // .subagent_type // empty' <<<"$input")"
cwd="$(jq -r '.cwd // empty' <<<"$input")"

ativo=0
[ "${SENTINELA_FORCE:-0}" = "1" ] && ativo=1
case "$agent" in *sentinela*) ativo=1 ;; esac

if [ "$ativo" = 0 ] && [ -n "$cwd" ]; then
  dir="$cwd"
  while [ -n "$dir" ] && [ "$dir" != "/" ]; do
    marker="$dir/.sentinela/ativo"
    if [ -f "$marker" ]; then
      criado="$(head -c 20 "$marker" | tr -dc '0-9')"
      agora="$(date +%s)"
      if [ -n "$criado" ] && [ $((agora - criado)) -lt 43200 ]; then ativo=1; fi
      break
    fi
    dir="$(dirname "$dir")"
  done
fi
[ "$ativo" = 1 ] || exit 0

# Padrões (ERE, sem diferenciar maiúsculas). C = posição de comando: início ou após ; & | ( ` $(
# com prefixos opcionais (sudo, env, VAR=valor, npx, uv run...). Assim "rg psql src" não bloqueia.
C='(^|[;&|(`]|\$\()[[:space:]]*((sudo|env|exec|time|nice|npx|bunx|uvx|pnpm|yarn|uv[[:space:]]+run|poetry[[:space:]]+run|pipenv[[:space:]]+run|bundle[[:space:]]+exec)[[:space:]]+|[A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+)*'
F='([[:space:]]|$)'
CLIENTES='(psql|pg_dump|pg_dumpall|pg_restore|pg_ctl|pg_isready|createdb|dropdb|mysql|mysqldump|mysqladmin|mariadb|mongosh|mongo|mongodump|mongorestore|mongoimport|redis-cli|sqlite3|sqlcmd|cqlsh|clickhouse-client|influx|cockroach)'
padroes=(
  # clientes de banco (inclui sudo/su com opções, ex.: sudo -u postgres psql)
  "${C}${CLIENTES}${F}"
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
  "${C}(python[0-9.]*|node|ruby|php|bun|deno)[[:space:]][^;&|]*-[ce][[:space:]].*(sqlite3\.connect|psycopg2?\.connect|asyncpg\.connect|create_engine|create_async_engine|MongoClient|redis\.Redis|StrictRedis|mysql\.connector|pymysql\.connect|PrismaClient|new[[:space:]]+(Pool|Client)\()"
)

for p in "${padroes[@]}"; do
  if grep -qiE -- "$p" <<<"$cmd"; then
    {
      echo "BLOQUEADO pelo sentinela: o comando acessa ou prepara acesso a banco de dados."
      echo "Regra: nunca acessar banco (nem de teste). Teste persistência com mocks/fakes do repositório ou da sessão/driver."
      echo "Se o resultado depende de banco real, registre como \"não validado (exige banco)\" e siga."
      echo "Padrão que casou: $p"
    } >&2
    exit 2
  fi
done
exit 0
