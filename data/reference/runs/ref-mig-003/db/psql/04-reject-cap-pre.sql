-- pre-upgrade: 2000000001 must be rejected (cap 2000000000)
INSERT INTO harbor_tank_stock (milliliters, cargo) VALUES (2000000001, 'CRUDE');
