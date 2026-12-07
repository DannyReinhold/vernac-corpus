-- post-upgrade: unchanged upper bound still accepts 50000
INSERT INTO mill_silo_stock (kilograms, grain) VALUES (50000, 'WHEAT');
