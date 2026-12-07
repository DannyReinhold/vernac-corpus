-- seed existing production rows (separate from Flyway, per acceptance protocol)
INSERT INTO farm_order_line (quantity, price_cents) VALUES (480, 250);
INSERT INTO farm_order_line (quantity, price_cents) VALUES (500, 999);
