
# Tomato Live – System Architecture

## 1. Overview

Tomato Live is a backend system built using FastAPI that manages food ordering, order processing, rider assignment, and delivery tracking.

The system uses PostgreSQL for persistent data storage and Redis for temporary, fast-changing data. Background workers and sweepers handle asynchronous processing and periodic system maintenance.

## 2. High-Level Architecture

```mermaid
flowchart TB
    CLIENT["Client Applications<br/>API Endpoints"]

    API["FastAPI Server"]

    REDIS[("Redis*")]
    DB[("PostgreSQL")]

    WORKERS["Background Workers*"]
    SWEEPERS["Sweepers*"]

    CLIENT --> API

    API <--> REDIS
    API <--> DB

    WORKERS -.-> REDIS
    WORKERS -.-> DB

    SWEEPERS -.-> REDIS
    SWEEPERS -.-> DB
```

## 3. Core Components

### 3.1 Client

The client interacts with the application through HTTP API endpoints.

Responsibilities:
- Send API requests.
- Submit order-related operations.
- Retrieve order information.
- Access delivery tracking information.
- Communicate with the backend through REST APIs.

### 3.2 FastAPI Server

FastAPI acts as the central application server and handles incoming client requests.

Responsibilities:
- HTTP request handling.
- Request validation and response serialization.
- Authentication and authorization.
- Business logic execution.
- Order lifecycle management.
- Database and Redis interactions.
- Error handling.

### 3.3 PostgreSQL

PostgreSQL serves as the primary persistent database.

Responsibilities:
- Store user information.
- Store order records.
- Maintain order state.
- Store idempotency records.
- Maintain persistent business data.
- Support transactional database operations.

PostgreSQL acts as the source of truth for persistent business-critical information.

### 3.4 Redis

Redis provides fast access to temporary and frequently changing data.

Responsibilities:
- Store rider location information.
- Maintain temporary delivery-related state.
- Support time-sensitive operations.
- Provide fast data retrieval.
- Support expiration of temporary records.

Redis reduces unnecessary database writes for frequently changing data.

### 3.5 Background Workers

Background workers execute asynchronous tasks independently of the main API request-response cycle.

Responsibilities may include:
- Processing background jobs.
- Handling asynchronous operations.
- Executing scheduled or queued tasks.
- Performing retryable operations.

### 3.6 Sweepers

Sweepers are periodic processes responsible for identifying and handling expired, stale, or incomplete operations.

Responsibilities may include:
- Detecting expired rider offers.
- Cleaning up stale temporary records.
- Recovering incomplete operations.
- Identifying orders stuck in intermediate states.
- Maintaining system consistency.

## 4. Data Flow

The general application flow is:

1. The client sends an HTTP request to a FastAPI endpoint.
2. FastAPI validates the request and executes the relevant business logic.
3. The application interacts with PostgreSQL for persistent data operations.
4. Redis is accessed when temporary or frequently changing data is required.
5. Background workers process asynchronous tasks.
6. Sweepers periodically inspect system state and handle expired or stale operations.
7. FastAPI returns the appropriate response to the client.

## 5. Data Storage Strategy

| Storage | Purpose | Data Characteristics |
|---|---|---|
| PostgreSQL | Primary database | Persistent business data |
| Redis | Fast temporary storage | Frequently changing and expiring data |

The application separates persistent business data from temporary operational state.

## 6. Reliability and Consistency

The architecture considers the following reliability requirements:

- **Idempotency:** Prevent duplicate processing of repeated requests.
- **Concurrency Control:** Protect critical operations against simultaneous conflicting requests.
- **Transactional Integrity:** Maintain consistency across related database operations.
- **Expiration Handling:** Prevent expired operations from being treated as valid.
- **Background Recovery:** Allow workers and sweepers to process or recover operations independently.
- **Failure Handling:** Handle database, Redis, and background-processing failures appropriately.

## 7. File Structure | LLD

```txt
tomato-live/
├── docker-compose.yml          # api, worker, sweeper, postgres, redis
├── Dockerfile
├── .env.example                # JWT_SECRET, WEBHOOK_SECRET, EVAL_ENABLED, DISPATCH_RADIUS_M, ...
├── pyproject.toml
├── README.md                   # architecture, SSE docs, answers to walkthrough Qs
├── alembic/                    # migrations
│   └── versions/
├── app/
│   ├── main.py                 # FastAPI app factory, routers, /docs, /health
│   ├── config.py               # pydantic-settings
│   ├── core/
│   │   ├── security.py         # JWT, password hashing, HMAC verify
│   │   ├── deps.py             # current_user, require_role(), db/redis deps
│   │   ├── errors.py           # AppError + exception handlers (one error format)
│   │   ├── logging.py          # JSON logs, request id middleware
│   │   └── rate_limit.py       # (bonus) Redis token bucket
│   ├── db/
│   │   ├── base.py             # engine, session
│   │   ├── redis.py            # Redis client, Lua script loader
│   │   └── models/
│   │       ├── user.py         # users, riders (capacity, load), restaurants
│   │       ├── order.py        # orders, order_items, order_events
│   │       ├── offer.py        # offers, assignments
│   │       ├── payment.py      # payments, payment_events (unique event id)
│   │       └── outbox.py       # transactional outbox
│   ├── schemas/                # pydantic request/response models
│   │   ├── auth.py  order.py  rider.py  payment.py  support.py  eval.py
│   ├── api/                    # HTTP layer only, no business logic
│   │   ├── auth.py             # POST /api/auth/login
│   │   ├── orders.py           # create, get, status
│   │   ├── riders.py           # location, offers, accept
│   │   ├── tracking.py         # GET /orders/:id/track (SSE)
│   │   ├── payments.py         # webhook
│   │   ├── support.py          # /support/ask, /admin/delays
│   │   └── eval.py             # /eval/actors (env-flag gated)
│   ├── services/               # business logic
│   │   ├── order_service.py    # create (idempotent), transitions
│   │   ├── state_machine.py    # transition table + role rules
│   │   ├── idempotency.py      # key store + request hash
│   │   ├── payment_service.py  # verify, dedupe, mark paid
│   │   ├── location_service.py # ping ingest, nearest search, offline
│   │   ├── dispatch_service.py # candidate selection, reserve, offer
│   │   ├── offer_service.py    # accept, expire, decline
│   │   ├── eta_service.py      # haversine + smoothing
│   │   ├── tracking_service.py # pub/sub fan-out to SSE
│   │   └── support/
│   │       ├── agent.py        # LLM tool-call loop + fallback
│   │       ├── tools.py        # get_order, get_eta, get_timeline...
│   │       └── delay_classifier.py
│   ├── workers/
│   │   ├── queue.py            # Redis Stream producer/consumer helpers
│   │   ├── dispatch_worker.py  # consumes dispatch.jobs
│   │   ├── outbox_relay.py     # outbox -> stream
│   │   └── sweeper.py          # offer expiry, offline riders, retries
│   └── lua/
│       └── reserve_slot.lua    # (optional) atomic capacity reservation
├── tests/
│   ├── conftest.py
│   ├── test_state_machine.py
│   ├── test_idempotency.py
│   ├── test_webhook.py         # forged, stale, replayed
│   ├── test_location.py
│   ├── test_dispatch_race.py   # parallel workers, 0 double assignment
│   ├── test_accept_after_timeout.py
│   ├── test_tracking_sse.py
│   └── test_support_grounding.py
└── scripts/
    └── simulate.py             # 200 orders + 100 moving riders, asserts no double assign

```

## 8. Architectural Principles

1. **Separation of Concerns:** Each component has a defined responsibility.
2. **Persistent Data Integrity:** PostgreSQL maintains critical business records.
3. **Fast Data Access:** Redis handles temporary and frequently changing information.
4. **Asynchronous Processing:** Background workers keep independent tasks outside the main request lifecycle.
5. **Operational Reliability:** Sweepers help identify and recover stale operations.
6. **Scalability:** Components can be scaled according to their workload.

## 9. Architecture Goal

Build a reliable, maintainable, and scalable backend system capable of handling concurrent order operations, rider assignment, and delivery tracking while maintaining data consistency and operational reliability.




