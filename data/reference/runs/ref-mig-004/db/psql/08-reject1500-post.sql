-- post-upgrade: the previously valid 1500 must now be REJECTED (tightened cap 800)
INSERT INTO mine_cart_load (kilograms, ore) VALUES (1500, 'COPPER');
