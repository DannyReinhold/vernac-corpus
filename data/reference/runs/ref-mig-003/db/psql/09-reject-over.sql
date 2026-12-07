-- post-upgrade: 3000000001 must still be rejected (cap 3000000000)
INSERT INTO harbor_tank_stock (milliliters, cargo) VALUES (3000000001, 'KEROSENE');
