-- V2__raise_quantity_bound.sql: raise the Quantity upper bound from 500 to 1000.
-- Constraint swap only; no applied migration is edited; existing rows must survive.
ALTER TABLE farm_order_line DROP CONSTRAINT farm_order_line_quantity_bound;
ALTER TABLE farm_order_line
    ADD CONSTRAINT farm_order_line_quantity_bound CHECK (quantity <= 1000);
