import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.not_implemented.conftest import auth, pay_order


@pytest.fixture(scope="module")
def actors(client):
    r = client.post(
        "/api/eval/actors",
        json={"riders": 1, "restaurants": 2, "customers": 2, "near": {"lat": 12.9, "lng": 77.6}},
    )
    return r.json()


def body(restaurant_id, qty=2, price=10.5):
    return {
        "restaurant_id": restaurant_id,
        "items": [{"name": "Margherita", "quantity": qty, "unit_price": price}],
        "delivery_lat": 12.95,
        "delivery_lng": 77.61,
    }


def place(client, actors, key=None, cust=0, rest=0, **kw):
    return client.post(
        "/api/orders",
        json=body(actors["restaurants"][rest]["id"], **kw),
        headers={**auth(actors["customers"][cust]["token"]), "Idempotency-Key": key or uuid.uuid4().hex},
    )


def placed_and_paid(client, actors, **kw):
    order = place(client, actors, **kw).json()
    assert pay_order(client, order["id"], order["total"]).status_code == 200
    return order["id"]


def move(client, token, order_id, status):
    return client.post(
        f"/api/orders/{order_id}/status", json={"status": status}, headers=auth(token)
    )


# ---- creation & idempotency -------------------------------------------------

def test_create_order_computes_total_server_side(client, actors):
    r = place(client, actors, qty=3, price=9.99)
    assert r.status_code == 201
    o = r.json()
    assert o["status"] == "PLACED"
    assert o["total"] == 29.97
    assert o["id"]


def test_same_key_same_body_returns_same_order(client, actors):
    key = uuid.uuid4().hex
    a = place(client, actors, key)
    b = place(client, actors, key)
    assert a.status_code == 201 and b.status_code == 200
    assert a.json()["id"] == b.json()["id"]


def test_same_key_different_body_is_rejected(client, actors):
    key = uuid.uuid4().hex
    assert place(client, actors, key, qty=1).status_code == 201
    r = place(client, actors, key, qty=2)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_keys_are_scoped_per_customer(client, actors):
    key = uuid.uuid4().hex
    a = place(client, actors, key, cust=0)
    b = place(client, actors, key, cust=1)
    assert a.status_code == b.status_code == 201
    assert a.json()["id"] != b.json()["id"]


def test_parallel_duplicates_create_exactly_one_order(client, actors):
    key = uuid.uuid4().hex
    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(lambda _: place(client, actors, key), range(20)))
    assert {r.status_code for r in results} <= {200, 201}
    assert sum(r.status_code == 201 for r in results) == 1
    assert len({r.json()["id"] for r in results}) == 1


def test_missing_idempotency_key_is_422(client, actors):
    r = client.post(
        "/api/orders",
        json=body(actors["restaurants"][0]["id"]),
        headers=auth(actors["customers"][0]["token"]),
    )
    assert r.status_code == 422


def test_unknown_restaurant_404_and_bad_input_422(client, actors):
    r = client.post(
        "/api/orders",
        json=body("does-not-exist"),
        headers={**auth(actors["customers"][0]["token"]), "Idempotency-Key": "k1"},
    )
    assert r.status_code == 404
    bad = body(actors["restaurants"][0]["id"], qty=0)
    r = client.post(
        "/api/orders", json=bad,
        headers={**auth(actors["customers"][0]["token"]), "Idempotency-Key": "k2"},
    )
    assert r.status_code == 422


def test_only_customers_can_create_orders(client, actors):
    r = client.post(
        "/api/orders",
        json=body(actors["restaurants"][0]["id"]),
        headers={**auth(actors["restaurants"][0]["token"]), "Idempotency-Key": "k3"},
    )
    assert r.status_code == 403
    r = client.post("/api/orders", json=body("x"), headers={"Idempotency-Key": "k4"})
    assert r.status_code == 401


# ---- reading ----------------------------------------------------------------

def test_get_order_access_rules(client, actors, admin_token):
    oid = place(client, actors).json()["id"]
    ok = lambda tok: client.get(f"/api/orders/{oid}", headers=auth(tok)).status_code
    assert ok(actors["customers"][0]["token"]) == 200
    assert ok(actors["restaurants"][0]["token"]) == 200
    assert ok(admin_token) == 200
    assert ok(actors["customers"][1]["token"]) == 403  # another customer
    assert ok(actors["restaurants"][1]["token"]) == 403  # another restaurant
    assert client.get("/api/orders/nope", headers=auth(admin_token)).status_code == 404


# ---- state machine over HTTP ------------------------------------------------

def test_happy_path(client, actors, admin_token):
    oid = placed_and_paid(client, actors)
    rest = actors["restaurants"][0]["token"]
    assert move(client, rest, oid, "ACCEPTED").json()["status"] == "ACCEPTED"
    assert move(client, rest, oid, "READY").json()["status"] == "READY"
    # No rider is assigned until dispatch exists (M5), so an admin drives the last legs.
    assert move(client, admin_token, oid, "PICKED_UP").json()["status"] == "PICKED_UP"
    assert move(client, admin_token, oid, "DELIVERED").json()["status"] == "DELIVERED"


def test_illegal_transitions_are_409(client, actors, admin_token):
    oid = place(client, actors).json()["id"]
    for target in ("READY", "PICKED_UP", "DELIVERED", "PLACED"):
        r = move(client, admin_token, oid, target)
        assert r.status_code == 409, target
        assert r.json()["error"]["code"] == "ILLEGAL_TRANSITION"
    assert client.get(f"/api/orders/{oid}", headers=auth(admin_token)).json()["status"] == "PLACED"


def test_no_cancel_after_pickup_and_terminal_is_final(client, actors, admin_token):
    oid = placed_and_paid(client, actors)
    rest = actors["restaurants"][0]["token"]
    for t in ("ACCEPTED", "READY"):
        move(client, rest, oid, t)
    move(client, admin_token, oid, "PICKED_UP")
    assert move(client, admin_token, oid, "CANCELLED").status_code == 409
    move(client, admin_token, oid, "DELIVERED")
    assert move(client, admin_token, oid, "CANCELLED").status_code == 409


def test_role_rules(client, actors, admin_token):
    oid = placed_and_paid(client, actors)
    cust = actors["customers"][0]["token"]
    other_rest = actors["restaurants"][1]["token"]
    rider = actors["riders"][0]["token"]

    assert move(client, cust, oid, "ACCEPTED").status_code == 403  # customer can't accept
    assert move(client, other_rest, oid, "ACCEPTED").status_code == 403  # not their order
    assert move(client, rider, oid, "ACCEPTED").status_code == 403  # rider unrelated to order
    assert move(client, actors["restaurants"][0]["token"], oid, "ACCEPTED").status_code == 200


def test_cancellation_rules(client, actors):
    rest = actors["restaurants"][0]["token"]
    cust = actors["customers"][0]["token"]

    a = place(client, actors).json()["id"]  # customer cancels while PLACED
    assert move(client, cust, a, "CANCELLED").json()["status"] == "CANCELLED"

    b = placed_and_paid(client, actors)  # customer cancels while ACCEPTED
    move(client, rest, b, "ACCEPTED")
    assert move(client, cust, b, "CANCELLED").status_code == 200

    c = placed_and_paid(client, actors)  # customer cannot cancel once READY...
    move(client, rest, c, "ACCEPTED")
    move(client, rest, c, "READY")
    assert move(client, cust, c, "CANCELLED").status_code == 403
    assert move(client, rest, c, "CANCELLED").status_code == 200  # ...restaurant can


def test_unknown_status_value_is_422(client, actors, admin_token):
    oid = place(client, actors).json()["id"]
    assert move(client, admin_token, oid, "TELEPORTED").status_code == 422
