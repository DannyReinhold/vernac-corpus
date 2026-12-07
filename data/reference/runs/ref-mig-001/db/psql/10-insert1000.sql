-- post-upgrade: quantity 1000 must now be accepted
INSERT INTO farm_order_line (quantity, price_cents) VALUES (1000, 100);
