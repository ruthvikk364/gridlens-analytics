# Gridlens

Smart-meter analytics for power distribution companies (DISCOMs): ingest meter data, find energy losses and theft, and forecast demand.

## What it does

- **Ingest** meter readings from CSV and CIM-XML files, processed in the background with Celery.
- **Theft detection** in three layers: rule checks, comparison against other meters on the same transformer, then an IsolationForest model for anomalies (unsupervised, because labelled theft data is rare).
- **Loss analysis** at feeder and transformer level.
- **Demand forecasting** with Holt-Winters (level + trend + seasonality).
- **Dashboards** for meters, feeders, losses, forecasts, solar, EV load, data quality, segmentation and reports.

## Stack

- **Backend:** FastAPI, SQLAlchemy + Alembic, TimescaleDB (Postgres), Celery + Redis, scikit-learn
- **Frontend:** Next.js (App Router), TypeScript
- **Tests:** pytest (ingest, persistence, losses, meters API)

## Run locally

```bash
docker compose up -d                 # TimescaleDB on 5433, Redis on 6380

cd backend
pip install -r requirements.txt
alembic upgrade head
python seed_data.py                  # optional sample data
uvicorn app.main:app --reload

# in another terminal
celery -A app.worker.celery_app worker --loglevel=info

cd frontend && npm install && npm run dev
```

Run the tests with `cd backend && pytest`.

## Layout

```
backend/app/
  ingest/      CSV + CIM-XML parsers and Celery tasks
  theft/       rules, peer comparison, IsolationForest
  losses/      feeder and transformer loss calculations
  forecast/    Holt-Winters demand forecasting
  meters/ quality/ segmentation/ solar/ ev/ reports/ ...
frontend/src/app/   one route per dashboard
```
