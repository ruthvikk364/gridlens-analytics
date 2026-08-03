# GridLens — Scaling Strategy & Architecture Roadmap

## The Scale Challenge

India is deploying 250 million smart meters under RDSS. At full deployment:

```
250M meters × 1 reading / 3 min = 1.39 MILLION writes/second
Per day:   120 BILLION rows (~12 TB raw)
Per month: ~360 TB
Per year:  ~4.3 PB
```

This document outlines how GridLens scales from pilot to national infrastructure.

---

## Current Architecture (Pilot — up to 5 Lakh Meters)

```
[AMISP MDMS] → [FastAPI] → [Data Quality Engine] → [TimescaleDB]
                    ↑                                      ↓
              [Celery + Redis]                    [ML / Analytics]
                                                       ↓
                                               [Next.js Dashboard]
```

| Component | Current Spec | Capacity |
|-----------|-------------|----------|
| FastAPI (single instance) | Async, uvicorn | ~1,000 req/s |
| TimescaleDB (single node) | Hypertable, compression | ~50,000 inserts/s |
| Celery + Redis | Async task queue | ~5,000 tasks/s |
| Storage | Single disk | ~500 GB |
| ML Pipeline | scikit-learn, in-process | Batch per scan |

**Sufficient for:** 1-5 AMISP pilots, up to 5 lakh meters, demo and early sales.

**Monthly infra cost:** ~₹5,000 (single cloud VM + managed Postgres)

---

## Stage 1: First AMISP Contract (5-50 Lakh Meters)

**Trigger:** First paying AMISP with 10L+ meters.

### Changes Required

```
[AMISP MDMS] → [Kafka (3 brokers)] → [Stream Processor] → [TimescaleDB Cluster]
                                             ↓
                                    [Real-time Rules Engine]
                                             ↓
                                      [Alert Dispatcher]
```

| Component | Upgrade | Why |
|-----------|---------|-----|
| Ingestion | Add Apache Kafka (3 brokers) | Buffer incoming data, handle MDMS push spikes |
| Database | TimescaleDB multi-node (3 nodes) | Parallel ingestion, read replicas for dashboards |
| API | FastAPI (3 instances + nginx LB) | Handle concurrent dashboard users |
| ML | Move to scheduled batch jobs (Celery Beat) | Nightly theft scans instead of on-demand |
| Storage | Enable TimescaleDB compression (90%+ reduction) | 30 days hot, compressed warm |

**Data volume:** ~500K readings/hour = ~140 inserts/sec (well within single Kafka + 3-node TimescaleDB)

**Monthly infra cost:** ₹1-2 lakh

**Engineering effort:** 2-3 weeks. Business logic (theft detection, loss calc, quality engine) unchanged. Only ingestion and storage layer changes.

---

## Stage 2: Multi-AMISP (50 Lakh - 1 Crore Meters)

**Trigger:** 3-5 AMISP contracts, multiple states.

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    INGESTION LAYER                           │
│  Kafka (10 brokers, 50 partitions)                          │
│  Meters hash-partitioned by tenant_id + feeder_id           │
│  Throughput: ~500K msg/sec                                   │
├─────────────────────────────────────────────────────────────┤
│                    STREAM PROCESSING                         │
│  Kafka Streams or Flink (10 task managers)                   │
│  ├─ Real-time data quality validation                        │
│  ├─ Real-time rule-based theft detection                     │
│  ├─ 5-min / 15-min / hourly pre-aggregation                 │
│  └─ Anomaly scoring (streaming Isolation Forest)             │
├─────────────────────────────────────────────────────────────┤
│                    STORAGE                                   │
│  Hot:  ClickHouse (5 nodes) — last 7 days, raw 3-min data  │
│  Warm: TimescaleDB (5 nodes) — 7-90 days, 15-min aggregates│
│  Cold: S3/MinIO + Parquet — 90+ days, query via Trino       │
├─────────────────────────────────────────────────────────────┤
│                    COMPUTE                                   │
│  API: FastAPI (10 instances + load balancer)                 │
│  ML:  Apache Spark for batch analytics                       │
│  Reports: Async workers on warm/cold data                    │
└─────────────────────────────────────────────────────────────┘
```

### Why ClickHouse at This Stage

TimescaleDB (Postgres-based) hits limits around 100K inserts/sec. ClickHouse is columnar, designed for analytics on time-series:
- 500K+ inserts/sec per node
- 10-50x faster analytical queries (GROUP BY time, meter, feeder)
- Built-in compression (10-20x)
- MergeTree engine with automatic partitioning

The API and business logic stay in FastAPI/Python. ClickHouse replaces TimescaleDB as the read layer for dashboards. TimescaleDB stays for warm data and complex joins.

### Multi-Tenancy at Scale

- Each AMISP's data is partitioned by `tenant_id` in Kafka, ClickHouse, and TimescaleDB
- Schema-per-tenant at pilot stage → partition-per-tenant at scale
- On-prem deployment option: Docker Compose for AMISPs who won't put data in cloud
- Hybrid: API in cloud, data stays on AMISP premises (edge processing)

**Monthly infra cost:** ₹5-10 lakh

**Engineering effort:** 6-8 weeks. Core rewrite of storage layer. Business logic unchanged.

---

## Stage 3: National Scale (1-10 Crore Meters)

**Trigger:** Major AMISP partnership or government contract.

### Changes from Stage 2

| Component | Stage 2 | Stage 3 |
|-----------|---------|---------|
| Kafka | 10 brokers | 30+ brokers, multi-DC |
| Stream processing | 10 Flink TMs | 30+ Flink TMs |
| ClickHouse | 5 nodes | 20+ nodes, sharded |
| Cold storage | Single S3 bucket | Multi-region, lifecycle policies |
| API | 10 instances | 20+ instances, regional deployment |
| ML | Single Spark cluster | Distributed ML on Spark/Ray |

### Additional Requirements

- **Geo-distributed deployment** — separate clusters per region (North, South, East, West, NE) to reduce latency
- **CDC (Change Data Capture)** — Debezium for real-time sync between AMISP MDMS and GridLens
- **Data lakehouse** — Apache Iceberg on S3 for unified batch + streaming analytics
- **ML feature store** — Feast or Redis for real-time per-meter feature vectors
- **Monitoring** — Prometheus + Grafana for infra, custom metrics for data pipeline health

**Monthly infra cost:** ₹15-30 lakh

---

## Stage 4: Full 250 Million Meters

**Trigger:** Becoming India's energy intelligence platform.

### The Full Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         EDGE LAYER                               │
│  On-prem agents at each AMISP/DISCOM                             │
│  ├─ Local data quality validation                                │
│  ├─ Local rule-based theft detection (immediate alerts)          │
│  ├─ Pre-aggregation (reduce 3-min → 15-min before upload)        │
│  └─ Encrypted upload to regional cluster                         │
├─────────────────────────────────────────────────────────────────┤
│                      INGESTION LAYER                             │
│  Kafka (100+ brokers across 5 regional clusters)                 │
│  ├─ 5M+ messages/sec aggregate capacity                          │
│  ├─ Partitioned by region → state → AMISP → feeder               │
│  └─ Multi-DC replication for durability                           │
├─────────────────────────────────────────────────────────────────┤
│                    STREAM PROCESSING                             │
│  Apache Flink (50+ task managers)                                │
│  ├─ Real-time data quality scoring                               │
│  ├─ Real-time rule-based anomaly detection                       │
│  ├─ Streaming aggregation (5-min, 15-min, hourly, daily)        │
│  ├─ Streaming energy balance computation                         │
│  └─ Alert dispatch to webhook/SMS/email                          │
├─────────────────────────────────────────────────────────────────┤
│                      STORAGE LAYER                               │
│                                                                  │
│  Hot (0-7 days):                                                 │
│    ClickHouse (20+ nodes, sharded by region)                     │
│    Raw 3-min data for real-time dashboards                       │
│    ~500K inserts/sec/node = 10M inserts/sec cluster              │
│                                                                  │
│  Warm (7-90 days):                                               │
│    Apache Druid or TimescaleDB cluster                           │
│    Pre-aggregated 15-min and hourly data                         │
│    Used for trend analysis, loss computation                     │
│                                                                  │
│  Cold (90+ days):                                                │
│    S3/MinIO + Apache Iceberg (Parquet)                           │
│    Full raw data archive                                          │
│    Query via Trino/Spark for historical analysis                  │
│                                                                  │
│  ML Feature Store:                                               │
│    Redis Cluster (100+ nodes)                                    │
│    Per-meter rolling statistics updated in real-time              │
│    Powers instant theft scoring on any meter query                │
├─────────────────────────────────────────────────────────────────┤
│                      COMPUTE LAYER                               │
│                                                                  │
│  API Gateway: Kong/Envoy → FastAPI (30+ instances)               │
│  ML Batch: Spark/Ray cluster for nightly theft scans             │
│  ML Online: TensorFlow Serving for real-time scoring             │
│  Reports: Dedicated async workers on warm/cold data              │
│  Forecasting: Prophet/NeuralProphet on Spark                     │
├─────────────────────────────────────────────────────────────────┤
│                    PRESENTATION LAYER                            │
│                                                                  │
│  Next.js frontend (CDN-served, regional)                         │
│  Mobile app for field inspection teams                           │
│  Embedded dashboards for DISCOM portals                          │
│  API for third-party integrations                                │
└─────────────────────────────────────────────────────────────────┘
```

### Key Design Principles at 250M Scale

**1. Edge-first processing**
Don't ship 1.39M readings/sec to the cloud. Process at the edge:
- Data quality validation happens on-prem at each AMISP
- Rule-based theft detection runs locally (zero-load, reverse flow = instant alert)
- Pre-aggregate 3-min → 15-min before uploading (reduces data volume 5x)
- Only anomalies and aggregates go to central cluster

This reduces central ingestion from 1.39M/sec to ~300K/sec.

**2. Tiered storage**
Not all data needs the same access speed:
- Last 7 days at full 3-min resolution (dashboards, real-time investigation)
- 7-90 days at 15-min resolution (trend analysis, reports)
- 90+ days archived in Parquet (regulatory compliance, annual audits)

Storage cost drops from ₹4.3 PB/year raw to ~200 TB/year effective.

**3. Partition everything by geography**
India's grid is regional. So is the data:
- North (UP, Rajasthan, HP, Delhi) → North cluster
- South (TN, AP, Karnataka, Kerala) → South cluster
- West (Maharashtra, Gujarat, MP) → West cluster
- East (Bihar, Odisha, WB, Jharkhand) → East cluster
- NE (Assam, Meghalaya, etc.) → NE cluster

Each regional cluster handles its own ingestion, processing, and serving. Cross-region queries (national reports) go through a federation layer.

**4. Eventual consistency is fine**
A DISCOM doesn't need real-time AT&C loss computation. 15-minute delay is perfectly acceptable for:
- Loss analytics (computed on warm data)
- Consumer segmentation (daily batch)
- Demand forecasting (hourly update)
- Compliance reports (monthly)

Only theft detection needs near-real-time (< 5 min for rule-based, < 1 hour for ML).

---

## Technology Choices by Stage

| Need | Pilot | Stage 1 | Stage 2 | Stage 3-4 |
|------|-------|---------|---------|-----------|
| Ingestion | REST API | Kafka (3) | Kafka (10) | Kafka (100+) |
| Stream processing | Celery | Celery | Flink (10) | Flink (50+) |
| Hot storage | TimescaleDB | TimescaleDB (3) | ClickHouse (5) | ClickHouse (20+) |
| Warm storage | Same | Same | TimescaleDB (5) | Druid/TimescaleDB |
| Cold storage | None | None | S3 + Parquet | S3 + Iceberg + Trino |
| ML | scikit-learn | scikit-learn | Spark | Spark/Ray + TF Serving |
| API | 1× FastAPI | 3× FastAPI | 10× FastAPI | 30× FastAPI + Gateway |
| Monitoring | Logs | Logs | Prometheus + Grafana | Full observability stack |

---

## Cost Projections

| Stage | Meters | Infra/month | Revenue/month | Margin |
|-------|--------|------------|--------------|--------|
| Pilot | <5L | ₹5K | ₹0 (free pilots) | — |
| Stage 1 | 5-50L | ₹1-2L | ₹7.5-12.5L | 80%+ |
| Stage 2 | 50L-1Cr | ₹5-10L | ₹1.25-2.5Cr | 75%+ |
| Stage 3 | 1-10Cr | ₹15-30L | ₹2.5-25Cr | 85%+ |
| Stage 4 | 25Cr (250M) | ₹30-50L | ₹62.5Cr | 90%+ |

Pricing: ₹2.5/meter/month (Professional tier)

At 250M meters, ₹62.5 Cr/month = **₹750 Cr/year revenue** on ₹6 Cr/year infra = **99% gross margin** (software economics).

---

## What Stays the Same Across All Stages

The entire business logic layer is portable:

- **Data Quality Engine** — validation rules, dedup, scoring (pure Python functions)
- **Loss Calculator** — AT&C formula, energy balance, localization (SQL queries adapt to any DB)
- **Theft Detection** — rule-based, statistical, ML layers (model code is DB-agnostic)
- **Transformer Health** — health scoring algorithm (pure computation)
- **Consumer Segmentation** — profiling logic (feature engineering)
- **Demand Forecasting** — exponential smoothing, seasonality (numpy)
- **Solar / EV Analysis** — capacity calculations (pure math)
- **Optimization Engine** — recommendation logic (cross-module aggregation)
- **Compliance Reporter** — report templates, PDF/Excel generation
- **API contracts** — all endpoint signatures remain identical

The only things that change are:
1. How data gets IN (REST → Kafka → Edge agents)
2. Where data is STORED (single DB → distributed storage tiers)
3. How data is QUERIED (direct SQL → federated queries)

This is why building the intelligence layer first is the right strategy. The plumbing is commodity infrastructure that scales with money. The intelligence is the moat.

---

## Migration Path

Each stage migration is incremental, not a rewrite:

**Pilot → Stage 1 (2-3 weeks)**
- Add Kafka between API and DB
- Set up TimescaleDB replication
- Add nginx load balancer
- Zero changes to business logic or API

**Stage 1 → Stage 2 (6-8 weeks)**
- Add ClickHouse for hot data
- Implement Flink stream processing
- Add S3 cold storage tier
- Migrate dashboards to read from ClickHouse
- Business logic unchanged, query layer adapts

**Stage 2 → Stage 3 (3-4 months)**
- Multi-region deployment
- Edge processing agents
- Spark-based ML pipeline
- Federation layer for cross-region queries
- API gateway with regional routing

**Stage 3 → Stage 4 (6-12 months)**
- Scale existing architecture horizontally
- Add mobile app for field teams
- Real-time ML scoring service
- Embedded analytics for DISCOM portals
- Full observability and SRE practices

---

## Key Principle

> Don't build for 250M meters today. Build intelligence for 5L meters, prove the value, then scale the plumbing when contracts demand it. Every successful data company followed this path — the intelligence is the moat, the infrastructure is commodity.
