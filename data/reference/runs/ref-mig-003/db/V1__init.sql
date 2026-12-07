-- V1__init.sql: harbor tank schema (baseline)
CREATE TABLE harbor_tank_stock (
    id          BIGSERIAL PRIMARY KEY,
    milliliters BIGINT NOT NULL,
    cargo       TEXT NOT NULL
);
ALTER TABLE harbor_tank_stock
    ADD CONSTRAINT harbor_tank_stock_bound CHECK (milliliters >= 0 AND milliliters <= 2000000000);
