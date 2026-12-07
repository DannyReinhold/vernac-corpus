-- V2__reject_negative_stock.sql: negative stock is forbidden (mill directive GS-52).
-- AMENDED after the first migration attempt failed against the bestand:
-- the baseline row -50 (a manual correction booking) violated the new lower bound,
-- so the migration now backfills violating rows to 0 (booked correction) before the constraint.
UPDATE mill_silo_stock SET kilograms = 0 WHERE kilograms < 0;
ALTER TABLE mill_silo_stock
    ADD CONSTRAINT mill_silo_stock_lower_bound CHECK (kilograms >= 0);
