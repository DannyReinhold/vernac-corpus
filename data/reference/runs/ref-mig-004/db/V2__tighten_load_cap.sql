-- V2__tighten_load_cap.sql: tighten the load cap from 2000 to 800 kilograms (mine safety directive MS-31).
-- Constraint swap only; existing rows (600, 700) are within the new bound and must survive.
ALTER TABLE mine_cart_load DROP CONSTRAINT mine_cart_load_bound;
ALTER TABLE mine_cart_load
    ADD CONSTRAINT mine_cart_load_bound CHECK (kilograms >= 0 AND kilograms <= 800);
