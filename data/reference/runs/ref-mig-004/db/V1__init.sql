-- V1__init.sql: mine cart schema (baseline)
CREATE TABLE mine_cart_load (
    id         BIGSERIAL PRIMARY KEY,
    kilograms  INT NOT NULL,
    ore        TEXT NOT NULL
);
ALTER TABLE mine_cart_load
    ADD CONSTRAINT mine_cart_load_bound CHECK (kilograms >= 0 AND kilograms <= 2000);
