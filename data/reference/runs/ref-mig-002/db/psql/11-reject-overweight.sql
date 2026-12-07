-- unchanged regression constraint: grams bound still enforced after the additive migration
INSERT INTO depot_shipment (grams, route) VALUES (25000, 'NORTH');
