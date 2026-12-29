#!/usr/bin/env bash
# A local copy of the app with its own empty database, for trying things. Usage: tests/people.sh [port]
set -e; ROOT=$(cd "$(dirname "$0")/.." && pwd); D=$(mktemp -d); P=${1:-8799}; ln -s "$ROOT/functions" "$D/functions"; ln -s "$ROOT/public" "$D/public"
cd "$D"; printf 'name = "nod-try"\ncompatibility_date = "2026-11-01"\npages_build_output_dir = "public"\n[[d1_databases]]\nbinding = "DB"\ndatabase_name = "nod"\ndatabase_id = "local"\n[vars]\nTRY = "1"\n' > wrangler.toml
${WRANGLER:-npx wrangler} d1 execute nod --local --file "$ROOT/people/schema.sql" >/dev/null 2>&1
exec ${WRANGLER:-npx wrangler} pages dev --port "$P" --ip 127.0.0.1 --live-reload=false
