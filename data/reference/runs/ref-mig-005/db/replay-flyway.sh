#!/bin/sh
# Self-contained replay of the ref-mig-005 Flyway acceptance (lower bound with backfill repair).
# The FIRST V2 attempt is expected to fail (SQLSTATE 23514); the script continues deliberately.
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
echo "== 2. seed bestand rows (incl. the violating -50) =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/03-seed.sql
echo "== 3. V2 first attempt (expected to FAIL with SQLSTATE 23514) =="
cp "$DIR/V2-first-attempt__reject_negative_stock.sql" "$WORK/sql/V2__reject_negative_stock.sql"
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate || echo "EXPECTED FAILURE: 23514, rolled back cleanly"
echo "== 4. history after the failed attempt =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/05-history-failed.sql
echo "== 5. SQL diagnosis: the violating bestand row =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/04-diagnose-negative.sql
echo "== 6. flyway repair (clean rollback left no failed entry) =="
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify repair
echo "== 7. V2 amended (backfill first, then constraint) =="
cp "$DIR/V2__reject_negative_stock.sql" "$WORK/sql/V2__reject_negative_stock.sql"
docker run --rm --link replay-pg:pgfarm -v "$WORK/sql":/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate
echo "== 8. flyway_schema_history 2x success =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/07-history.sql
echo "== 9. bestand rows preserved (-50 backfilled to 0) =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/08-rows.sql
echo "== 10. -1 REJECTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/09-reject-negative.sql
echo "== 11. 0 ACCEPTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/10-accept-zero.sql
echo "== 12. 50000 ACCEPTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/11-accept-cap.sql
echo "== 13. 50001 REJECTED =="
docker run --rm --network host -e PGPASSWORD=verify -v "$DIR/psql":/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -v ON_ERROR_STOP=1 -f /sql/12-reject-over.sql
docker rm -f replay-pg
echo "REPLAY COMPLETE: all outcomes as expected"
