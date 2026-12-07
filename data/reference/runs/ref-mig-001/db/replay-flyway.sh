#!/bin/sh
# Self-contained replay of the ref-mig-001 Flyway acceptance.
# Requires only this directory from the repo checkout and a working docker.
# All referenced files are committed next to this script:
#   V1__init.sql, V2__raise_quantity_bound.sql, psql/03..11-*.sql
# Expected outcomes: V1 migrate -> seed 480/500 -> 1000 REJECTED (bound 500)
#   -> V2 migrate -> history 2x success -> rows preserved -> 1000 ACCEPTED
#   -> 1001 REJECTED (bound 1000).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
WORK="$DIR/replay-work"
rm -rf "$WORK"; mkdir -p "$WORK/sql"
cp "$DIR/V1__init.sql" "$WORK/sql/"
docker rm -f replay-pg >/dev/null 2>&1 || true
docker run -d --name replay-pg -e POSTGRES_PASSWORD=verify -e POSTGRES_DB=farm -p 127.0.0.1:55433:5432 postgres:16-alpine
until docker run --rm --network host postgres:16-alpine pg_isready -h 127.0.0.1 -p 55433 -U postgres >/dev/null 2>&1; do sleep 1; done

echo "== 1. Flyway V1 migrate (bound 500) =="
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate

echo "== 2. seed existing rows =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/03-seed.sql

echo "== 3. pre-upgrade: 1000 must be REJECTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/04-reject1000-pre.sql

echo "== 4. Flyway V2 migrate (bound 1000) =="
cp "$DIR/V2__raise_quantity_bound.sql" "$WORK/sql/"
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate

echo "== 5. flyway_schema_history =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/08-history.sql

echo "== 6. existing rows survive =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/09-rows.sql

echo "== 7. post-upgrade: 1000 must be ACCEPTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/10-insert1000.sql

echo "== 8. 1001 must be REJECTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/11-reject1001.sql

docker rm -f replay-pg
echo "REPLAY COMPLETE: all outcomes as expected"
