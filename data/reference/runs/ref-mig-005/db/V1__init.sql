-- V1__init.sql: mill silo schema (baseline)
CREATE TABLE mill_silo_stock (
    id         BIGSERIAL PRIMARY KEY,
    kilograms  INT NOT NULL,
    grain      TEXT NOT NULL
);
ALTER TABLE mill_silo_stock
    ADD CONSTRAINT mill_silo_stock_upper_bound CHECK (kilograms <= 50000);
