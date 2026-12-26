# import json
# import time
# import uuid
# from concurrent.futures import ThreadPoolExecutor

# import pytest

# from app.config import get_settings
# from app.services.payment_service import sign_webhook
# from tests.conftest import auth, pay_order

# SECRET = get_settings().webhook_secret


# @pytest.fixture(scope="module")
# def actors(client):
#     r = client.post(
#         "/api/eval/actors",
#         json={"riders": 0, "restaurants": 1, "customers": 1, "near": {"lat": 12.9, "lng": 77.6}},
#     )
#     return r.json()


# def new_order(client, actors):
#     r = client.post(
#         "/api/orders",
#         json={
#             "restaurant_id": actors["restaurants"][0]["id"],
#             "items": [{"name": "Dosa", "quantity": 2, "unit_price": 7.25}],
#             "delivery_lat": 12.9,
#             "delivery_lng": 77.6,
#         },
#         headers={**auth(actors["customers"][0]["token"]), "Idempotency-Key": uuid.uuid4().hex},
#     )
#     return r.json()


# def get(client, actors, oid):
#     return client.get(f"/api/orders/{oid}", headers=auth(actors["customers"][0]["token"])).json()


# def raw_event(order_id, amount, event_id=None, type_="payment.succeeded"):
#     return json.dumps(
#         {"id": event_id or f"evt_{uuid.uuid4().hex}", "type": type_,
#          "data": {"order_id": order_id, "amount": amount}}
#     ).encode()


# def post(client, raw, signature):
#     headers = {"Content-Type": "application/json"}
#     if signature is not None:
#         headers["X-Signature"] = signature
#     return client.post("/api/payments/webhook", content=raw, headers=headers)


# def accept(client, actors, oid):
#     return client.post(
#         f"/api/orders/{oid}/status",
#         json={"status": "ACCEPTED"},
#         headers=auth(actors["restaurants"][0]["token"]),
#     )


# # ---- happy path and the payment gate ----------------------------------------

# def test_new_order_is_unpaid_and_cannot_be_accepted(client, actors):
#     o = new_order(client, actors)
#     assert o["payment_status"] == "PENDING"
#     r = accept(client, actors, o["id"])
#     assert r.status_code == 409 and r.json()["error"]["code"] == "PAYMENT_REQUIRED"


# def test_valid_webhook_marks_paid_and_unlocks_accept(client, actors):
#     o = new_order(client, actors)
#     r = pay_order(client, o["id"], o["total"])
#     assert r.status_code == 200 and r.json()["status"] == "processed"
#     assert get(client, actors, o["id"])["payment_status"] == "PAID"
#     assert accept(client, actors, o["id"]).status_code == 200


# # ---- forged / tampered / malformed ------------------------------------------

# def test_forged_signature_is_rejected(client, actors):
#     o = new_order(client, actors)
#     raw = raw_event(o["id"], o["total"])
#     r = post(client, raw, sign_webhook("whsec_wrong_secret", raw))
#     assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_SIGNATURE"
#     assert get(client, actors, o["id"])["payment_status"] == "PENDING"


# def test_tampered_body_is_rejected(client, actors):
#     o = new_order(client, actors)
#     signed = raw_event(o["id"], o["total"], event_id="evt_fixed")
#     sig = sign_webhook(SECRET, signed)
#     tampered = signed.replace(b"7.25", b"0.01").replace(b"14.5", b"0.01")
#     assert tampered != signed
#     assert post(client, tampered, sig).status_code == 401


# def test_missing_and_malformed_signature_headers(client, actors):
#     o = new_order(client, actors)
#     raw = raw_event(o["id"], o["total"])
#     assert post(client, raw, None).status_code == 401
#     assert post(client, raw, "garbage").status_code == 401
#     assert post(client, raw, "t=abc,v1=deadbeef").status_code == 401
#     assert post(client, raw, f"t={int(time.time())}").status_code == 401
#     assert get(client, actors, o["id"])["payment_status"] == "PENDING"


# def test_editing_the_timestamp_invalidates_the_signature(client, actors):
#     o = new_order(client, actors)
#     raw = raw_event(o["id"], o["total"])
#     old = sign_webhook(SECRET, raw, timestamp=int(time.time()) - 3600)
#     _, v1 = old.split(",")
#     refreshed = f"t={int(time.time())},{v1}"  # attacker bumps t but cannot re-sign
#     assert post(client, raw, refreshed).status_code == 401


# # ---- replay -----------------------------------------------------------------

# @pytest.mark.parametrize("offset", [-600, 600])
# def test_stale_or_future_timestamp_is_rejected(client, actors, offset):
#     o = new_order(client, actors)
#     raw = raw_event(o["id"], o["total"])
#     r = post(client, raw, sign_webhook(SECRET, raw, timestamp=int(time.time()) + offset))
#     assert r.status_code == 401 and r.json()["error"]["code"] == "STALE_SIGNATURE"
#     assert get(client, actors, o["id"])["payment_status"] == "PENDING"


# def test_replayed_event_is_acknowledged_but_not_reprocessed(client, actors):
#     o = new_order(client, actors)
#     raw = raw_event(o["id"], o["total"], event_id="evt_replay_1")
#     first = post(client, raw, sign_webhook(SECRET, raw))
#     second = post(client, raw, sign_webhook(SECRET, raw))
#     assert first.json()["status"] == "processed"
#     assert second.status_code == 200 and second.json()["status"] == "duplicate"


# def test_second_event_for_paid_order_changes_nothing(client, actors):
#     o = new_order(client, actors)
#     assert pay_order(client, o["id"], o["total"]).json()["status"] == "processed"
#     r = pay_order(client, o["id"], o["total"])  # different event id, same order
#     assert r.status_code == 200 and r.json()["status"] == "already_paid"


# def test_parallel_duplicates_process_exactly_once(client, actors):
#     o = new_order(client, actors)
#     raw = raw_event(o["id"], o["total"], event_id="evt_parallel_1")
#     with ThreadPoolExecutor(max_workers=10) as pool:
#         results = list(pool.map(lambda _: post(client, raw, sign_webhook(SECRET, raw)), range(10)))
#     outcomes = [r.json()["status"] for r in results]
#     assert all(r.status_code == 200 for r in results)
#     assert outcomes.count("processed") == 1
#     assert outcomes.count("duplicate") == 9


# # ---- business validation ----------------------------------------------------

# def test_amount_mismatch_is_rejected_and_event_id_stays_usable(client, actors):
#     o = new_order(client, actors)
#     bad = raw_event(o["id"], o["total"] - 1, event_id="evt_mismatch")
#     r = post(client, bad, sign_webhook(SECRET, bad))
#     assert r.status_code == 422 and r.json()["error"]["code"] == "AMOUNT_MISMATCH"
#     assert get(client, actors, o["id"])["payment_status"] == "PENDING"

#     good = raw_event(o["id"], o["total"], event_id="evt_mismatch")
#     assert post(client, good, sign_webhook(SECRET, good)).json()["status"] == "processed"


# def test_unknown_order_404(client):
#     raw = raw_event("no-such-order", 10)
#     assert post(client, raw, sign_webhook(SECRET, raw)).status_code == 404


# def test_invalid_payload_and_unsupported_type(client, actors):
#     junk = b"not json"
#     assert post(client, junk, sign_webhook(SECRET, junk)).status_code == 422

#     o = new_order(client, actors)
#     missing = json.dumps({"id": "e1", "type": "payment.succeeded", "data": {}}).encode()
#     assert post(client, missing, sign_webhook(SECRET, missing)).status_code == 422

#     other = raw_event(o["id"], o["total"], type_="payment.failed")
#     r = post(client, other, sign_webhook(SECRET, other))
#     assert r.status_code == 200 and r.json()["status"] == "ignored"
#     assert get(client, actors, o["id"])["payment_status"] == "PENDING"
