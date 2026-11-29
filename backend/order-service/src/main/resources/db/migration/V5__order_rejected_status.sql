-- REJECTED: the order's product was removed from the catalog after the order was placed
-- (ADR-0016). System-owned and terminal (ADR-0015); failure_reason says why, as "CODE: message".
-- V1 declared the status CHECK inline, so Postgres named it orders_status_check. No IF EXISTS:
-- a wrong name must fail the migration, not leave the old CHECK in place.
ALTER TABLE orders DROP CONSTRAINT orders_status_check;

ALTER TABLE orders
    ADD CONSTRAINT orders_status_check
        CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED', 'REJECTED'));

ALTER TABLE orders ADD COLUMN failure_reason VARCHAR(500);
