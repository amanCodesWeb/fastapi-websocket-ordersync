#!/usr/bin/env bash
# ── OrderSync — Real-Time Order Management System ─────────────────────
# Start the project locally (no Docker).
#
# Usage:
#   ./start.sh
#
# Then open http://127.0.0.1:8000 in your browser.
# ──────────────────────────────────────────────────────────────────────

set -euo pipefail

echo "=== OrderSync — Real-Time Order Management ==="
echo ""

# Check for .venv
if [ ! -f .venv/bin/activate ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

# Activate
source .venv/bin/activate

# Install deps if needed
pip install -q -r requirements.txt

# Check .env
if [ ! -f .env ]; then
  echo "Creating .env from .env.example..."
  cp .env.example .env
  echo "  --> Edit .env to match your PostgreSQL credentials"
fi

# Check PostgreSQL
if ! pg_isready -q 2>/dev/null; then
  echo "ERROR: PostgreSQL is not running. Start it first."
  exit 1
fi

# Ensure database exists
createdb ordersync 2>/dev/null || echo "Database 'ordersync' already exists."

# Apply the trigger script
echo "Applying database trigger..."
PGPASSWORD="${PGPASSWORD:-}" psql -U "${PGUSER:-postgres}" -d ordersync -f scripts/init-db.sql 2>/dev/null || true

echo ""
echo "Starting server at http://127.0.0.1:8000"
echo ""

uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
