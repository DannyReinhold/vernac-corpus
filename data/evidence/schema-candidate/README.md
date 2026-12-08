# Replay the inspection-schema upgrade

From the corpus root, run the Java 25 source launchers with the published
Vernac 1.0.0 compiler and runtime, the Maven plugin and Maven API, Flyway
core and PostgreSQL support, and the PostgreSQL JDBC driver on the classpath.
The recorded database run used PostgreSQL 16.9 and Flyway 12.4.0.

```sh
java -cp "$VERNAC_TEST_CLASSPATH" data/evidence/schema-candidate/Replay.java data/evidence/schema-candidate /tmp/inspection-schema-run
java -cp "$VERNAC_TEST_CLASSPATH" data/evidence/schema-candidate/CheckPostgres.java data/evidence/schema-candidate /tmp/inspection-schema-run "$DISPOSABLE_POSTGRES_ADMIN_URL" "$DISPOSABLE_POSTGRES_USER"
```

Use a fresh output directory and a disposable PostgreSQL server with a
`CREATEDB` role. The runner was tested with an isolated passwordless test
server on loopback. It calls the published Maven plugin's schema-check goal
directly and then exercises Flyway on a separate database with an old row.
`expected/` contains the compiler's generated artifacts.
