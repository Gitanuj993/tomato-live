# Tomato Live: milestone checklist

Don't start a milestone until the previous one's **Gate** passes. Each milestone ends with a commit

## M0: Skeleton (about 1 hr)
- [ x ] Create the repo with `pyproject.toml`, `Dockerfile` and `docker-compose.yml` (api, postgres, redis)
- [ ] `app/main.py` with `/health` and `/docs`
- [ ] `config.py` reading env vars (`JWT_SECRET`, `WEBHOOK_SECRET`, `EVAL_ENABLED`)
- [ ] Alembic is set up and runs
- [ ] One error format via `core/errors.py` (`{"error": {"code","message","details"}}`)
- [ ] `.env.example` and a first README stub

**Gate:** `docker compose up` serves `/docs`, and a bad request returns the standard error shape.

## M1: Auth + eval hook (about 2 hrs)
- [ ] Models: users, riders (capacity, load), restaurants
- [ ] JWT issue and verify, plus `require_role()` dependency
- [ ] `POST /api/eval/actors`, gated by `EVAL_ENABLED`, returning exactly `{riders, restaurants, customers}` with `id`, `token`, `capacity`
- [ ] Test: a customer token is rejected on a rider route (403) and a missing token gets 401

**Gate:** you can create 5 riders, 2 restaurants and 3 customers with one curl call and use their tokens.

## M2: Orders + state machine + idempotency (about 3 hrs)
- [ ] Models: orders, order_events, idempotency keys
- [ ] `state_machine.py` as a transition table plus which role may trigger each
- [ ] `POST /api/orders` with `Idempotency-Key` (same key and body returns the same order, same key with a different body returns 409)
- [ ] `POST /api/orders/:id/status` and `GET /api/orders/:id` (`id`, `status`, `total`)
- [ ] Cancellation rules (allowed up to READY, blocked after PICKED_UP)
- [ ] Tests: every illegal transition returns 409, and 20 parallel creates with one key give exactly 1 order

**Gate:** `test_state_machine` and `test_idempotency` pass.

## M3: Payments webhook (about 2 hrs)
- [ ] `payments` and `payment_events` tables, with a unique index on event id
- [ ] `POST /api/payments/webhook` verifies HMAC over `"<t>.<raw body>"`, using the raw bytes and a constant-time compare
- [ ] Reject a bad signature, a missing header and a timestamp older than 5 min
- [ ] Replayed event id returns 200 without re-processing
- [ ] Check that the amount matches the order total
- [ ] Block ACCEPTED until PAID (409 `PAYMENT_REQUIRED`)
- [ ] Tests: forged, stale, replayed and wrong-amount events

**Gate:** all four bad-webhook cases are rejected or ignored, and a good event unlocks ACCEPTED.

## M4: Rider locations (about 2 hrs)
- [ ] `POST /api/riders/:id/location` (a rider can post only their own)
- [ ] A Redis pipeline does `GEOADD riders:geo` plus `ZADD rider:lastseen`
- [ ] `nearest_riders(lat, lng, radius)` with `GEOSEARCH`
- [ ] Sweeper job: `lastseen` older than 60s gets `ZREM` from the GEO set (OFFLINE)
- [ ] Test: a rider who stops pinging for 60s is not returned by the nearest search

**Gate:** you can measure ping throughput (aim for several hundred per second locally) and offline detection works.

## M5: Dispatch (about 6 hrs, the biggest milestone)
Build it in this order:
- [ ] **5a Queue:** outbox table, relay into a Redis Stream, and a worker with a consumer group and ack. READY enqueues a job in the same transaction.
- [ ] **5b Offers:** `offers` and `assignments` tables, with a partial unique index on `assignments(order_id) WHERE active`
- [ ] **5c Selection:** worker finds the nearest ONLINE riders and skips those who already declined or timed out
- [ ] **5d Capacity:** atomic `UPDATE riders SET load=load+1 WHERE id=? AND load<capacity RETURNING`, reserved at offer time
- [ ] **5e Offer endpoints:** `GET /api/riders/:id/offers` and `POST …/accept` (conditional update on `status='PENDING' AND expires_at>now()`, then `orders.rider_id IS NULL`)
- [ ] **5f Expiry:** sweeper expires offers after 30s, releases the slot and re-enqueues
- [ ] **5g No riders:** retry with backoff and a wider radius
- [ ] **Race tests:**
  - [ ] 10 workers dispatching the same order give 1 assignment
  - [ ] 1 rider with capacity 2 and 10 simultaneous orders ends with at most 2 assigned
  - [ ] An accept after the 30s timeout returns 409 `OFFER_EXPIRED`
  - [ ] Two riders accepting the same order at once means one wins and one gets 409

**Gate:** all race tests pass repeatedly (run them 20 times in a loop).

## M6: Live tracking + ETA (about 3 hrs)
- [ ] `eta_service.py` (haversine ÷ speed, pickup leg plus delivery leg)
- [ ] Publish order status changes and rider pings to `track:{order_id}`
- [ ] `GET /api/orders/:id/track` as SSE, with a snapshot on connect and heartbeat comments every 15s
- [ ] Only the order's customer, the restaurant or an admin can subscribe
- [ ] Document the event types and payloads in the README
- [ ] Test: connect, send pings, and see `rider_location` and a decreasing `eta` arrive

**Gate:** with `curl -N` on the track URL, events appear live as you post pings.

## M7: AI support (about 3 hrs)
- [ ] `tools.py` with `get_order`, `get_rider_location`, `get_eta`, `get_order_timeline`
- [ ] `agent.py` runs a tool-call loop with a system prompt that says to answer only from tool results
- [ ] Deterministic fallback when there's no LLM key
- [ ] `POST /api/support/ask` (a customer can ask only about their own orders)
- [ ] `delay_classifier.py` (rule-based, with the reasons listed in the design)
- [ ] Admin endpoint listing late orders with their reason
- [ ] Tests: an unknown order says "not found", a status answer matches the DB, and a "why late?" answer cites a real event

**Gate:** you cannot get the endpoint to state a status that the DB doesn't hold.

## M8: Harden + ship (about 4 hrs)
- [ ] `scripts/simulate.py`: 100 moving riders and 300 orders in 2 min, asserting 0 double assignments and 0 over-capacity at the end
- [ ] Run it locally and fix whatever breaks (expect to find bugs here)
- [ ] Rate limiting on login, webhook and pings (this is also a bonus)
- [ ] Deploy with `EVAL_ENABLED=true` and `WEBHOOK_SECRET=whsec_aiopen_r2_test`
- [ ] Run the simulator against the deployed URL
- [ ] README covers architecture, how to run, the SSE docs, and written answers to the three walkthrough questions
- [ ] Make the repo public

**Gate:** the simulator passes against the live deployment.

## Bonus (only after M8)
- [ ] Rate limiting (if not done in M8)
- [ ] Surge-aware assignment (weight the rider score by local demand)
- [ ] Batching 2 orders on one route

## Priorities if time runs short
Cut in this order: bonus, then M7's LLM part (keep the deterministic fallback), then the M6 ETA smoothing. Don't cut M2, M3 or M5, since they're worth 45 of the 100 points and most of the viva questions.

Shall I begin M0 and M1 now?