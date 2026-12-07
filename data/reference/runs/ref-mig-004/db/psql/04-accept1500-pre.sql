-- pre-upgrade: 1500 is within the old cap 2000 (probe inside a rolled-back transaction,
-- so no row persists that would violate the tightened bound later)
BEGIN;
INSERT INTO mine_cart_load (kilograms, ore) VALUES (1500, 'COPPER');
ROLLBACK;
