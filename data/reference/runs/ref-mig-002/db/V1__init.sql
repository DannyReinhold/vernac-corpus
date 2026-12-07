-- V1__init.sql: depot shipment schema (baseline)
CREATE TABLE depot_shipment (
    id    BIGSERIAL PRIMARY KEY,
    grams INT NOT NULL,
    route TEXT NOT NULL
);
ALTER TABLE depot_shipment
    ADD CONSTRAINT depot_shipment_grams_bound CHECK (grams >= 100 AND grams <= 20000);
