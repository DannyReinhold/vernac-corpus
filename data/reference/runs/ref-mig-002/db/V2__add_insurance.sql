-- V2__add_insurance.sql: additive insurance column (ticket SH-88), bound 0..50000, default 0.
-- No existing constraint is touched; existing rows keep their values and get the default.
ALTER TABLE depot_shipment ADD COLUMN insurance_cents INT NOT NULL DEFAULT 0;
ALTER TABLE depot_shipment
    ADD CONSTRAINT depot_shipment_insurance_bound CHECK (insurance_cents >= 0 AND insurance_cents <= 50000);
