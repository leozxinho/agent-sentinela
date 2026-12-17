#!/usr/bin/env bash
# Gate de Clean Architecture: procura imports de framework, ORM, HTTP, fila, nuvem, IA
# e leitura de ambiente nas camadas de domínio e aplicação.
# Uso: check-imports.sh [dir ...]
#   Sem argumentos, detecta pastas domain/ entities/ core/ application/ usecases/ use_cases/.
#   Padrões extras (um ERE por linha, # comenta): .sentinela/imports-proibidos.txt
#   Exceções (um ERE por linha, casado contra "arquivo:linha:conteúdo"): .sentinela/imports-permitidos.txt
# Saída: 0 APROVADO | 1 REPROVADO (lista arquivo:linha) | 3 nenhuma pasta de camada encontrada
set -u

dirs=("$@")
if [ ${#dirs[@]} -eq 0 ]; then
  while IFS= read -r d; do dirs+=("$d"); done < <(
    find . -type d \( -name node_modules -o -name .venv -o -name venv -o -name vendor -o -name dist \
      -o -name build -o -name .git -o -name tests -o -name test -o -name __pycache__ -o -name .sentinela \) -prune -o \
      -type d \( -name domain -o -name entities -o -name core -o -name application -o -name usecases -o -name use_cases \) -print 2>/dev/null | sort
  )
fi
if [ ${#dirs[@]} -eq 0 ]; then
  echo "SEM CAMADAS: nenhuma pasta domain/application encontrada; passe as pastas como argumento."
  exit 3
fi

PY='^[[:space:]]*(from|import)[[:space:]]+(fastapi|flask|django|starlette|litestar|sanic|sqlalchemy|sqlmodel|tortoise|peewee|psycopg|psycopg2|asyncpg|pymysql|pymongo|motor|beanie|redis|celery|kombu|pika|aio_pika|aiokafka|kafka|confluent_kafka|dramatiq|rq|requests|httpx|aiohttp|urllib3|boto3|botocore|google\.cloud|azure|torch|torchvision|cv2|ultralytics|onnxruntime|tensorflow|keras|mediapipe|pydantic_settings|dotenv)([.[:space:],]|$)|os\.environ|os\.getenv'
TS='(from[[:space:]]+|require\([[:space:]]*|import\([[:space:]]*)['"'"'"](express|fastify|koa|hono|@nestjs/[^'"'"'"]+|next(/[^'"'"'"]*)?|typeorm|@prisma/client|prisma|mongoose|mongodb|sequelize|drizzle-orm[^'"'"'"]*|knex|pg|mysql2|ioredis|redis|bullmq|bull|amqplib|kafkajs|axios|node-fetch|got|undici|@aws-sdk/[^'"'"'"]+|@google-cloud/[^'"'"'"]+|onnxruntime-node|onnxruntime-web|@tensorflow/[^'"'"'"]+|opencv4nodejs|dotenv)['"'"'"]|process\.env'
GO='"(net/http|database/sql|github\.com/gin-gonic/gin|github\.com/labstack/echo[^"]*|github\.com/go-chi/chi[^"]*|github\.com/gofiber/fiber[^"]*|gorm\.io/[^"]+|github\.com/jackc/pgx[^"]*|github\.com/lib/pq|go\.mongodb\.org/[^"]+|github\.com/redis/go-redis[^"]*|github\.com/aws/aws-sdk-go[^"]*|cloud\.google\.com/[^"]+|gocv\.io/[^"]+|github\.com/eclipse/paho[^"]*)"|os\.Getenv|os\.LookupEnv'
JAVA='^[[:space:]]*import[[:space:]]+(static[[:space:]]+)?(org\.springframework|jakarta\.persistence|javax\.persistence|jakarta\.ws|javax\.ws|org\.hibernate|com\.fasterxml\.jackson|okhttp3|org\.apache\.http|software\.amazon|com\.amazonaws)|System\.getenv'

extra=""
[ -f .sentinela/imports-proibidos.txt ] && extra="$(grep -vE '^[[:space:]]*(#|$)' .sentinela/imports-proibidos.txt | paste -sd'|' -)"
permitidos=""
[ -f .sentinela/imports-permitidos.txt ] && permitidos="$(grep -vE '^[[:space:]]*(#|$)' .sentinela/imports-permitidos.txt | paste -sd'|' -)"

busca() { # $1 padrão, $2.. includes
  local pat="$1"; shift
  local inc=()
  for g in "$@"; do inc+=(--include="$g"); done
  grep -rnE "${inc[@]}" --exclude='*_test.go' --exclude='test_*.py' --exclude='*_test.py' \
    --exclude='*.spec.*' --exclude='*.test.*' -- "$pat" "${dirs[@]}" 2>/dev/null
}

achados="$(
  busca "$PY" '*.py'
  busca "$TS" '*.ts' '*.tsx' '*.js' '*.mjs' '*.cjs'
  busca "$GO" '*.go'
  busca "$JAVA" '*.java' '*.kt'
  [ -n "$extra" ] && busca "$extra" '*'
)"
[ -n "$permitidos" ] && [ -n "$achados" ] && achados="$(grep -vE -- "$permitidos" <<<"$achados")"
achados="$(sed '/^$/d' <<<"$achados" | sort -u)"

echo "Pastas verificadas: ${dirs[*]}"
if [ -z "$achados" ]; then
  echo "APROVADO: nenhum import de infraestrutura nas camadas internas."
  exit 0
fi
echo "REPROVADO: $(wc -l <<<"$achados") violação(ões) da regra de dependência:"
echo "$achados"
exit 1
