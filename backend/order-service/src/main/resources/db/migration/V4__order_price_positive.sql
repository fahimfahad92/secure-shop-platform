-- A placed order always has a positive catalog price (ADR-0005, finding #22). Since the
-- ADR-0015 order-create revision a row is inserted only after Product Service answered with a
-- valid price, so every row is priced; this CHECK keeps a bad reply or a bug from storing 0.
ALTER TABLE orders
    ADD CONSTRAINT orders_price_positive CHECK (unit_price > 0 AND total_price > 0);
