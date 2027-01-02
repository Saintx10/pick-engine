#!/usr/bin/env bash
# A local copy of Nod (and, one port below, of the owner's app) with an empty database of their own, for trying things. Usage: tests/people.sh [port]
set -e; ROOT=$(cd "$(dirname "$0")/.." && pwd); P=${1:-8799}; S=$(mktemp -d); W=${WRANGLER:-npx wrangler}
copy() { D=$(mktemp -d); ln -s "$ROOT/$1functions" "$D/functions"; ln -s "$ROOT/$1public" "$D/public"; printf 'name = "nod-try"\ncompatibility_date = "2026-11-01"\npages_build_output_dir = "public"\n[[d1_databases]]\nbinding = "DB"\ndatabase_name = "nod"\ndatabase_id = "local"\n[vars]\nTRY = "1"\n' > "$D/wrangler.toml"; cd "$D"; }
copy ""; $W d1 execute nod --local --persist-to "$S" --file "$ROOT/people/schema.sql" >/dev/null 2>&1; echo "$S" > "${TMPDIR:-/tmp}/nod-try"
( copy "desk/"; cp -r "$ROOT/desk/public" x && rm public && mv x public && cp "$ROOT"/public/{board,results,robot,exams}.json public/; exec $W pages dev --port $((P - 1)) --ip 127.0.0.1 --live-reload=false --persist-to "$S" --inspector-port 9330 ) &
exec $W pages dev --port "$P" --ip 127.0.0.1 --live-reload=false --persist-to "$S"
