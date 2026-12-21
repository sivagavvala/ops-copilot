#!/usr/bin/env bash
# Stop Langfuse to free RAM. Data is kept; start again with:
#   cd infra/langfuse/langfuse && docker compose up -d langfuse-web langfuse-worker
#
# To DELETE all Langfuse data as well:   bash infra/langfuse/stop.sh --wipe
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/langfuse"
if [[ "${1:-}" == "--wipe" ]]; then
  read -rp "Delete ALL Langfuse traces, users and volumes? type 'wipe': " ans
  [[ "$ans" == "wipe" ]] && docker compose down -v || echo "aborted"
else
  docker compose down
fi
