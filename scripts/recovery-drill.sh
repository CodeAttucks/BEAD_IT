#!/usr/bin/env bash
set -euo pipefail
: "${DATABASE_ADMIN_URL:?CI disposable database URL required}"
[[ "$DATABASE_ADMIN_URL" == "postgresql://postgres@127.0.0.1:5432/beadit_test" ]] || { echo "Refusing non-CI database"; exit 1; }
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 1
# Reuse the existing CI service's matching client binaries.
mapfile -t containers < <(docker ps --filter ancestor=postgis/postgis:16-3.4 --format '{{.ID}}')
[[ ${#containers[@]} -eq 1 ]] || { echo "Expected exactly one PostgreSQL 16 CI service"; exit 1; }
pg_container="${containers[0]}"
pg_client(){ docker exec -i "$pg_container" "$@"; }
for utility in pg_dump pg_restore psql createdb dropdb; do
 version=$(pg_client "$utility" --version)
 [[ "$version" =~ PostgreSQL\)\ 16\. ]] || { echo "Incompatible PostgreSQL client: $utility"; exit 1; }
done
server_version=$(pg_client psql -X -U postgres -d beadit_test -Atc 'SHOW server_version_num')
[[ "$server_version" =~ ^16[0-9]{4}$ ]] || { echo "Expected PostgreSQL 16 server"; exit 1; }
echo "PostgreSQL 16 backup and restore client/server versions verified"
[[ "${GITHUB_RUN_ID:-}" =~ ^[0-9]+$ && "${GITHUB_RUN_ATTEMPT:-}" =~ ^[0-9]+$ ]] || exit 1
umask 077
work=$(mktemp -d)
target="beadit_restore_${GITHUB_RUN_ID}_${GITHUB_RUN_ATTEMPT}"
created=0
cleanup(){ local status=$?; if [[ "$created" == 1 ]]; then pg_client dropdb -U postgres --if-exists "$target" || status=1; fi; rm -rf "$work"; exit "$status"; }
trap cleanup EXIT
openssl rand -hex 32 > "$work/key"
pg_client pg_dump -U postgres --format=custom beadit_test | openssl enc -aes-256-ctr -pbkdf2 -salt -pass file:"$work/key" -out "$work/backup.enc"
# Authenticate ciphertext separately with a distinct random HMAC key.
openssl rand -hex 32 > "$work/mac-key"
openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(cat "$work/mac-key")" "$work/backup.enc" > "$work/mac"
openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(cat "$work/mac-key")" "$work/backup.enc" | cmp - "$work/mac"
cp "$work/backup.enc" "$work/tampered.enc"
printf '\001' >> "$work/tampered.enc"
original=$(openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(cat "$work/mac-key")" -binary "$work/backup.enc" | xxd -p)
tampered=$(openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(cat "$work/mac-key")" -binary "$work/tampered.enc" | xxd -p)
[[ "$original" != "$tampered" ]]
pg_client createdb -U postgres "$target"
created=1
openssl enc -d -aes-256-ctr -pbkdf2 -pass file:"$work/key" -in "$work/backup.enc" | pg_client pg_restore --exit-on-error -U postgres -d "$target"
for table in projects recommendations agent_tasks commercial_records spatial_assets audit_events; do
 source_count=$(pg_client psql -X -v ON_ERROR_STOP=1 -U postgres -d beadit_test -Atc "SELECT count(*) FROM $table")
 restored_count=$(pg_client psql -X -v ON_ERROR_STOP=1 -U postgres -d "$target" -Atc "SELECT count(*) FROM $table")
 [[ "$source_count" == "$restored_count" ]]
 source_digest=$(pg_client psql -X -v ON_ERROR_STOP=1 -U postgres -d beadit_test -Atc "SELECT to_jsonb(t)::text FROM $table t ORDER BY id" | sha256sum)
 restored_digest=$(pg_client psql -X -v ON_ERROR_STOP=1 -U postgres -d "$target" -Atc "SELECT to_jsonb(t)::text FROM $table t ORDER BY id" | sha256sum)
 [[ "$source_digest" == "$restored_digest" ]]
done
echo "Isolated encrypted recovery row-count, content digest and ciphertext mutation checks passed"
