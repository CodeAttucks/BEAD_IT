#!/usr/bin/env bash
set -euo pipefail
: "${DATABASE_ADMIN_URL:?CI disposable database URL required}"
[[ "$DATABASE_ADMIN_URL" == "postgresql://postgres@127.0.0.1:5432/beadit_test" ]] || { echo "Refusing non-CI database"; exit 1; }
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 1
umask 077
work=$(mktemp -d)
target="beadit_restore_${GITHUB_RUN_ID}_${GITHUB_RUN_ATTEMPT}"
cleanup(){ dropdb -h 127.0.0.1 -U postgres --if-exists "$target"; rm -rf "$work"; }
trap cleanup EXIT
openssl rand -hex 32 > "$work/key"
pg_dump --format=custom "$DATABASE_ADMIN_URL" | openssl enc -aes-256-ctr -pbkdf2 -salt -pass file:"$work/key" -out "$work/backup.enc"
# Authenticate ciphertext separately with a distinct random HMAC key.
openssl rand -hex 32 > "$work/mac-key"
openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(cat "$work/mac-key")" "$work/backup.enc" > "$work/mac"
openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(cat "$work/mac-key")" "$work/backup.enc" | cmp - "$work/mac"
createdb -h 127.0.0.1 -U postgres "$target"
openssl enc -d -aes-256-ctr -pbkdf2 -pass file:"$work/key" -in "$work/backup.enc" | pg_restore --exit-on-error -h 127.0.0.1 -U postgres -d "$target"
for table in projects recommendations agent_tasks commercial_records spatial_assets audit_events; do
 source_count=$(psql "$DATABASE_ADMIN_URL" -Atc "SELECT count(*) FROM $table")
 restored_count=$(psql -h 127.0.0.1 -U postgres -d "$target" -Atc "SELECT count(*) FROM $table")
 [[ "$source_count" == "$restored_count" ]]
done
echo "Isolated encrypted recovery row-count drill passed"
