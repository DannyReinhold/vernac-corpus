-- V2__raise_tank_cap.sql: raise the stock cap from 2000000000 to 3000000000 (harbor directive HR-77).
-- Constraint swap only; no applied migration is edited; existing rows must survive.
ALTER TABLE harbor_tank_stock DROP CONSTRAINT harbor_tank_stock_bound;
ALTER TABLE harbor_tank_stock
    ADD CONSTRAINT harbor_tank_stock_bound CHECK (milliliters >= 0 AND milliliters <= 3000000000);
