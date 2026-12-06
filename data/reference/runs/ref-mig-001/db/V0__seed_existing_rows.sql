-- seed existing production rows before the upgrade (apply before V2)
INSERT INTO farm_order_line (quantity, price_cents) VALUES (480, 250);
INSERT INTO farm_order_line (quantity, price_cents) VALUES (500, 999);
