#!/bin/sh
# Self-contained replay of the ref-mig-004 Flyway acceptance (cap tightening).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
WORK="$DIR/replay-work"
rm -rf "$WORK"; mkdir -p "$WORK/sql"
cp "$DIR/V1__init.sql" "$WORK/sql/"
docker rm -f replay-pg >/dev/null 2>&1 || true
docker run -d --name replay-pg -e POSTGRES_PASSWORD=verify -e POSTGRES_DB=farm -p 127.0.0.1:55433:5432 postgres:16-alpine
until docker run --rm --network host postgres:16-alpine pg_isready -h 127.0.0.1 -p 55433 -U postgres >/dev/null 2>&1; do sleep 1; done
echo "== 1. Flyway V1 migrate (cap 2000) =="
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate
echo "== 2. seed existing rows (within the tightened bound) =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/03-seed.sql
echo "== 3. pre-upgrade: 1500 accepted (rolled-back probe) =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/04-accept1500-pre.sql
echo "== 4. Flyway V2 migrate (cap 800) =="
cp "$DIR/V2__tighten_load_cap.sql" "$WORK/sql/"
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate
echo "== 5. flyway_schema_history =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/06-history.sql
echo "== 6. rows preserved =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/07-rows.sql
echo "== 7. previously valid 1500 now REJECTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/08-reject1500-post.sql
echo "== 8. new boundary 800 accepted =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/09-accept-cap.sql
echo "== 9. 801 REJECTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/10-reject-over.sql
docker rm -f replay-pg
echo "REPLAY COMPLETE: all outcomes as expected"
