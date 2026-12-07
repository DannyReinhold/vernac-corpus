-- FIRST ATTEMPT (superseded, never applied to any environment - the failed
-- DDL transaction rolled back completely, so the schema history kept no entry):
ALTER TABLE mill_silo_stock
    ADD CONSTRAINT mill_silo_stock_lower_bound CHECK (kilograms >= 0);
-- Failed on the build host against the bestand with SQLSTATE 23514:
-- row (id 2, kilograms -50) violated the new constraint. Diagnosed with
-- psql/04-diagnose-negative.sql, repaired via the amended V2 (backfill first).
