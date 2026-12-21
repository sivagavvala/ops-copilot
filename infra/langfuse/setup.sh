#!/usr/bin/env bash
# Self-host Langfuse with Docker Compose, fully headless.
#
#   bash infra/langfuse/setup.sh                 # from the repo root
#   LANGFUSE_ADMIN_EMAIL=you@x.com bash infra/langfuse/setup.sh
#
# What it does (follows https://langfuse.com/self-hosting/deployment/docker-compose):
#   1. checks docker / compose / ports / free RAM
#   2. downloads Langfuse's official docker-compose.yml into infra/langfuse/langfuse/
#   3. generates random secrets + a first user, org, project and API keys
#      (headless init: https://langfuse.com/self-hosting/administration/headless-initialization)
#   4. copies the project API keys into the repo's .env
#   5. starts ONLY langfuse-web + langfuse-worker (and their databases); the optional
#      AI Gateway container is skipped to save RAM
#   6. waits for /api/public/health
#
# Safe to re-run: existing secrets are kept, nothing is overwritten.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
LF_DIR="$HERE/langfuse"
COMPOSE_URL="https://raw.githubusercontent.com/langfuse/langfuse/main/docker-compose.yml"
ADMIN_EMAIL="${LANGFUSE_ADMIN_EMAIL:-admin@ops-copilot.dev}"

say()  { printf '\n==> %s\n' "$*"; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- 1. checks
say "Checking prerequisites"
for bin in docker curl openssl ss; do command -v "$bin" >/dev/null || die "$bin not found"; done
docker compose version >/dev/null 2>&1 || die "'docker compose' missing. Ubuntu: sudo apt install docker-compose-v2"
docker info >/dev/null 2>&1 || die "cannot talk to Docker. Run: sudo usermod -aG docker \$USER  then log out and back in"

avail_mb=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
echo "MemAvailable: ${avail_mb} MB"
if (( avail_mb < 6000 )); then
  echo "WARNING: Langfuse recommends 16 GiB for the full stack; you have ${avail_mb} MB free."
  echo "         Close browsers/IDEs first, or expect heavy swapping. Ctrl+C now to abort (5s)."
  sleep 5
fi

busy=()
for port in 3000 3030 5432 6379 8123 9000 9090 9091; do
  ss -ltn "sport = :$port" | grep -q LISTEN && busy+=("$port")
done
if (( ${#busy[@]} )) && ! docker ps --format '{{.Names}}' | grep -q langfuse; then
  die "ports already in use: ${busy[*]} (another Postgres/Redis/app?). Free them and re-run."
fi

# ---------------------------------------------------------------- 2. compose file
mkdir -p "$LF_DIR"
cd "$LF_DIR"
if [[ ! -f docker-compose.yml ]]; then
  say "Downloading Langfuse docker-compose.yml"
  curl -fsSL "$COMPOSE_URL" -o docker-compose.yml
fi

# ---------------------------------------------------------------- 3. secrets + headless init
if [[ -f .env ]]; then
  say "infra/langfuse/langfuse/.env exists, keeping existing secrets"
else
  say "Generating secrets and initial user/project"
  PG=$(openssl rand -hex 16)
  MINIO=$(openssl rand -hex 16)
  # No quotes around values: Langfuse's docs say compose must not get double-quoted values.
  cat > .env <<ENV
DATABASE_URL=postgresql://postgres:${PG}@postgres:5432/postgres
POSTGRES_PASSWORD=${PG}
SALT=$(openssl rand -hex 16)
ENCRYPTION_KEY=$(openssl rand -hex 32)
NEXTAUTH_SECRET=$(openssl rand -hex 32)
CLICKHOUSE_PASSWORD=$(openssl rand -hex 16)
REDIS_AUTH=$(openssl rand -hex 16)
MINIO_ROOT_PASSWORD=${MINIO}
LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY=${MINIO}
LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY=${MINIO}
LANGFUSE_S3_BATCH_EXPORT_SECRET_ACCESS_KEY=${MINIO}
LANGFUSE_INIT_ORG_ID=ops-copilot
LANGFUSE_INIT_ORG_NAME=Ops Copilot
LANGFUSE_INIT_PROJECT_ID=ops-copilot
LANGFUSE_INIT_PROJECT_NAME=ops-copilot
LANGFUSE_INIT_PROJECT_PUBLIC_KEY=pk-lf-$(openssl rand -hex 16)
LANGFUSE_INIT_PROJECT_SECRET_KEY=sk-lf-$(openssl rand -hex 16)
LANGFUSE_INIT_USER_EMAIL=${ADMIN_EMAIL}
LANGFUSE_INIT_USER_NAME=admin
LANGFUSE_INIT_USER_PASSWORD=$(openssl rand -hex 12)
ENV
  chmod 600 .env
fi

get() { grep -E "^$1=" .env | cut -d= -f2-; }
PK=$(get LANGFUSE_INIT_PROJECT_PUBLIC_KEY)
SK=$(get LANGFUSE_INIT_PROJECT_SECRET_KEY)

# ---------------------------------------------------------------- 4. repo .env
say "Writing project keys into $REPO_ROOT/.env"
[[ -f "$REPO_ROOT/.env" ]] || cp "$REPO_ROOT/.env.example" "$REPO_ROOT/.env"
set_kv() {  # replace KEY=... line, or append it
  if grep -qE "^$1=" "$REPO_ROOT/.env"; then
    sed -i "s|^$1=.*|$1=$2|" "$REPO_ROOT/.env"
  else
    echo "$1=$2" >> "$REPO_ROOT/.env"
  fi
}
set_kv LANGFUSE_BASE_URL http://localhost:3000
set_kv LANGFUSE_PUBLIC_KEY "$PK"
set_kv LANGFUSE_SECRET_KEY "$SK"
chmod 600 "$REPO_ROOT/.env"

# ---------------------------------------------------------------- 5. start
say "Starting langfuse-web + langfuse-worker (first pull is ~1 GB)"
docker compose up -d langfuse-web langfuse-worker

# ---------------------------------------------------------------- 6. wait
say "Waiting for http://localhost:3000/api/public/health (up to 5 min)"
ok=
for _ in $(seq 1 60); do
  if curl -sf http://localhost:3000/api/public/health; then ok=1; break; fi
  sleep 5
done
echo
docker compose ps
[[ -n "$ok" ]] || die "not healthy after 5 min. Check: cd $LF_DIR && docker compose logs langfuse-web"

say "Langfuse is up: http://localhost:3000"
echo "Login: $(get LANGFUSE_INIT_USER_EMAIL) / $(get LANGFUSE_INIT_USER_PASSWORD)"
echo "(stored in infra/langfuse/langfuse/.env, which git ignores)"
