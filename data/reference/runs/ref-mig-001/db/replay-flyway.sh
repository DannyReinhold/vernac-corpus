#!/bin/sh
# Replay of the ref-mig-001 Flyway acceptance (executed 2026-12-06 on the build host).
# Expects: docker, a disposable PostgreSQL 16, Flyway 10 (docker image flyway/flyway:10-alpine),
# and this directory mounted at /fly (sql/ contains only V1 at first, psql/ holds the check files).
set -e
docker run -d --name replay-pg -e POSTGRES_PASSWORD=verify -e POSTGRES_DB=farm -p 127.0.0.1:55433:5432 postgres:16-alpine
until docker run --rm --network host postgres:16-alpine pg_isready -h 127.0.0.1 -p 55433 -U postgres; do sleep 1; done

# 1) V1 via Flyway, then validate
docker run --rm --link replay-pg:pgfarm -v /fly/sql:/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate
docker run --rm --link replay-pg:pgfarm -v /fly/sql:/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify validate

# 2) seed existing rows separately (never a Flyway migration), then 3) 1000 must be REJECTED pre-upgrade
docker run --rm --network host -e PGPASSWORD=verify -v /fly/psql:/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/03-seed.sql
docker run --rm --network host -e PGPASSWORD=verify -v /fly/psql:/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/04-reject1000-pre.sql

# 4) add V2, migrate + validate, 5) history, 6) data checks (old rows preserved, 1000 ok, 1001 rejected)
cp /fly/migrations/V2__raise_quantity_bound.sql /fly/sql/
docker run --rm --link replay-pg:pgfarm -v /fly/sql:/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify migrate
docker run --rm --link replay-pg:pgfarm -v /fly/sql:/flyway/sql:ro flyway/flyway:10-alpine -url=jdbc:postgresql://pgfarm:5432/farm -user=postgres -password=verify validate
docker run --rm --network host -e PGPASSWORD=verify -v /fly/psql:/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/08-history.sql
docker run --rm --network host -e PGPASSWORD=verify -v /fly/psql:/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/09-rows.sql
docker run --rm --network host -e PGPASSWORD=verify -v /fly/psql:/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/10-insert1000.sql
docker run --rm --network host -e PGPASSWORD=verify -v /fly/psql:/sql:ro postgres:16-alpine psql -h 127.0.0.1 -p 55433 -U postgres -d farm -f /sql/11-reject1001.sql
docker rm -f replay-pg
echo replay-complete
