# OrderSync — Real-Time Order Management

Real-time order dashboard with live WebSocket updates via PostgreSQL LISTEN/NOTIFY.
Built with **FastAPI**, **PostgreSQL**, and vanilla JS (no frameworks).

## Quick Start

```bash
createdb ordersync
cp .env.example .env         # edit DB creds if needed
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
psql -U postgres -d ordersync -f scripts/init-db.sql
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open **http://127.0.0.1:8000**

## Pages

| Path             | Description                          |
|------------------|--------------------------------------|
| `/`              | Dashboard — CRUD + live WS updates   |
| `/notifications` | Activity log — audit trail with diffs |

## API

| Method   | Endpoint                   | Description        |
|----------|----------------------------|--------------------|
| `GET`    | `/api/orders`              | List orders        |
| `POST`   | `/api/orders`              | Create order       |
| `PUT`    | `/api/orders/{id}`         | Update order       |
| `PATCH`  | `/api/orders/{id}/status`  | Change status      |
| `DELETE` | `/api/orders/{id}`         | Delete order       |
| `GET`    | `/api/notifications`       | Activity log       |

Statuses: `pending`, `shipped`, `delivered`

## WebSocket — `ws://host/ws/orders`

Events: `order_created`, `order_updated`, `status_changed`, `order_deleted`

## Architecture

CRUD endpoints write to PostgreSQL. A DB trigger fires `pg_notify('order_changes', ...)` on
every INSERT/UPDATE/DELETE. A FastAPI background listener receives the NOTIFY and broadcasts
to all WebSocket clients. Mutations are also logged to a `notifications` table (JSONB diffs).

This decouples broadcast from the API layer — even direct SQL changes reach every client.
