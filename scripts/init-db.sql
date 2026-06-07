-- ── PostgreSQL Trigger for LISTEN/NOTIFY ─────────────────────────────
--
-- This script is run automatically by docker-compose via
-- docker-entrypoint-initdb.d. It creates:
--   1. The orders table (if SQLAlchemy hasn't created it yet)
--   2. A trigger function that sends a JSON payload via pg_notify
--   3. A trigger on INSERT / UPDATE / DELETE
--
-- The FastAPI background listener (app/listeners.py) receives these
-- notifications and broadcasts them to all connected WebSocket clients.
-- ─────────────────────────────────────────────────────────────────────

-- Create the orders table (idempotent — IF NOT EXISTS)
CREATE TABLE IF NOT EXISTS orders (
    id          SERIAL PRIMARY KEY,
    customer_name VARCHAR(255) NOT NULL,
    product_name  VARCHAR(255) NOT NULL,
    status        VARCHAR(50)  NOT NULL DEFAULT 'pending',
    updated_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create the enum type if it doesn't exist (SQLAlchemy may create it)
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'order_status') THEN
    CREATE TYPE order_status AS ENUM ('pending', 'shipped', 'delivered');
  END IF;
END
$$;

-- Trigger function: broadcast order changes via NOTIFY
CREATE OR REPLACE FUNCTION notify_order_change()
RETURNS trigger AS $$
DECLARE
  payload json;
BEGIN
  payload := json_build_object(
    'event', CASE
      WHEN TG_OP = 'INSERT'  THEN 'order_created'
      WHEN TG_OP = 'UPDATE'  THEN 'order_updated'
      WHEN TG_OP = 'DELETE'  THEN 'order_deleted'
    END,
    'data', json_build_object(
      'id',           COALESCE(NEW.id, OLD.id),
      'customer_name', COALESCE(NEW.customer_name, OLD.customer_name),
      'product_name',  COALESCE(NEW.product_name, OLD.product_name),
      'status',        COALESCE(NEW.status, OLD.status),
      'updated_at',    COALESCE(NEW.updated_at, OLD.updated_at)
    )
  );

  PERFORM pg_notify('order_changes', payload::text);
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Drop existing trigger first so this script is idempotent
DROP TRIGGER IF EXISTS trg_order_change ON orders;

CREATE TRIGGER trg_order_change
  AFTER INSERT OR UPDATE OR DELETE ON orders
  FOR EACH ROW
  EXECUTE FUNCTION notify_order_change();
