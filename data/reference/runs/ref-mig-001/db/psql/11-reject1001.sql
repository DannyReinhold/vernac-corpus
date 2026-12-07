-- post-upgrade: quantity 1001 must still be rejected (bound 1000)
INSERT INTO farm_order_line (quantity, price_cents) VALUES (1001, 100);
