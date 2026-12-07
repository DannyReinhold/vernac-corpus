-- insurance above the cap must be rejected
INSERT INTO depot_shipment (grams, route, insurance_cents) VALUES (5000, 'WEST', 50001);
