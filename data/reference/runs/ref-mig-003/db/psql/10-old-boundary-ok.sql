-- post-upgrade: the old rejected boundary 2000000001 is now valid
INSERT INTO harbor_tank_stock (milliliters, cargo) VALUES (2000000001, 'CRUDE');
