-- seed existing rows before the upgrade (row 2 is a manual negative correction booking)
INSERT INTO mill_silo_stock (kilograms, grain) VALUES (12000, 'WHEAT');
INSERT INTO mill_silo_stock (kilograms, grain) VALUES (-50, 'RYE');
