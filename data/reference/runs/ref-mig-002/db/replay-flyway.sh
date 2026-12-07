#!/bin/sh
# Self-contained replay of the ref-mig-002 Flyway acceptance (additive upgrade).
# Requires only this directory from the repo checkout and a working docker.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
WORK="$DIR/replay-work"
rm -rf "$WORK"; mkdir -p "$WORK/sql"
cp "$DIR/V1__init.sql" "$WORK/sql/"
docker rm -f replay-pg >/dev/null 2>&1 || true
docker run -d --name replay-pg -e POSTGRES_PASSWORD=verify -e POSTGRES_DB=farm -p 127.0.0.1:55433:5432 postgres:16-alpine
until docker run --rm --network host postgres:16-alpine pg_isready -h 127.0.0.1 -p 55433 -U postgres >/dev/null 2>&1; do sleep 1; done
echo "== 1. Flyway V1 migrate =="
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate
echo "== 2. seed existing rows =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/03-seed.sql
echo "== 3. rows pre-upgrade =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/04-rows-pre.sql
echo "== 4. Flyway V2 migrate (additive insurance column) =="
cp "$DIR/V2__add_insurance.sql" "$WORK/sql/"
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate
echo "== 5. flyway_schema_history =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/06-history.sql
echo "== 6. rows preserved with default insurance =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/07-rows-post.sql
echo "== 7. insert with default ok =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/08-insert-default.sql
echo "== 8. insurance at cap accepted =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/09-insert-insured.sql
echo "== 9. insurance 50001 REJECTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/10-reject50001.sql
echo "== 10. grams 25000 still REJECTED (unchanged regression constraint) =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/11-reject-overweight.sql
docker rm -f replay-pg
echo "REPLAY COMPLETE: all outcomes as expected"
