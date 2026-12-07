-- pre-upgrade check: quantity 1000 must be rejected by CHECK farm_order_line_quantity_bound (bound 500)
INSERT INTO farm_order_line (quantity, price_cents) VALUES (1000, 100);
