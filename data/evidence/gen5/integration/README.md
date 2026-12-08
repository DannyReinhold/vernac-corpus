# PostgreSQL and warm-daemon evidence

The dispatch model exercises a guarded state transition, a generated
repository with two sort keys and absent-field filtering, and a recorded
event delivered synchronously and read back through the generated JDBC
event store. The reservation model uses a different pattern: a guarded
optional range bound and a cancellation that changes the result of a
state-filtered query.

Run the fixture with Java 25, Vernac 1.0.0, runtime JDBC dependencies and
the PostgreSQL JDBC driver. In a disposable PostgreSQL cluster, create a
new database and a dedicated login role called `vernac_replay` with
`NOSUPERUSER NOBYPASSRLS`. Set `VERNAC_TEST_JDBC_URL`,
`VERNAC_TEST_CLASSPATH` and, as needed, `VERNAC_TEST_DB_USER`,
`VERNAC_TEST_DB_PASSWORD` and `VERNAC_TEST_RUNTIME_PASSWORD`.
The owner connection applies the generated schema. The restricted connection
executes repositories and event persistence.

```sh
bash data/evidence/gen5/integration/replay.sh > data/evidence/gen5/integration/postgres-result.txt
python data/evidence/gen5/integration/build.py --classpath "$VERNAC_TEST_CLASSPATH"
python data/evidence/gen5/replay_warm.py
python eval/test_warm.py
```
