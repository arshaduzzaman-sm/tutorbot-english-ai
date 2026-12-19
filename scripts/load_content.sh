#!/usr/bin/env bash
# Adds practice questions that are new in content/ to the running local database, keeping all user data.
# `make reset` is no longer needed to get new questions after `make update`. Existing questions are not changed.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 scripts/build_seed.py >/dev/null
project="$(sed -n 's/^project_id *= *"\(.*\)"/\1/p' supabase/config.toml)"
db="supabase_db_${project}"
docker inspect "$db" >/dev/null 2>&1 || { echo "Local Supabase is not running: run make start first." >&2; exit 1; }

count() { docker exec "$db" psql -U postgres -d postgres -Atc "select count(*) from public.questions"; }
before="$(count)"
{
  echo "begin;"
  grep -E '^insert into public\.(questions|question_options) ' supabase/seed.sql
  echo "commit;"
} | docker exec -i "$db" psql -U postgres -d postgres -q -v ON_ERROR_STOP=1 >/dev/null
after="$(count)"
echo "Practice questions: $before before, $after now ($((after - before)) added). Your progress was not changed."
