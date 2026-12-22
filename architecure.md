

# file structure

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