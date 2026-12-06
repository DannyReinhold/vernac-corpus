-- V1__init.sql: initial farm pricing schema (baseline migration, applied first)
CREATE TABLE farm_order_line (
    id           BIGSERIAL PRIMARY KEY,
    quantity     INT NOT NULL,
    price_cents  INT NOT NULL
);
ALTER TABLE farm_order_line
    ADD CONSTRAINT farm_order_line_quantity_bound CHECK (quantity <= 500);
