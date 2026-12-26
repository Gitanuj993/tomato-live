import time
import uuid

import jwt

from tests.conftest import auth


def _email() -> str:
    return f"u{uuid.uuid4().hex[:10]}@example.com"


def _register(client, email=None, **extra):
    return client.post(
        "/api/auth/register",
        json={"email": email or _email(), "password": "password123", "name": "Test", **extra},
    )


def test_register_login_me(client):
    email = _email()
    r = _register(client, email)
    assert r.status_code == 201
    assert r.json()["role"] == "customer"

    r = client.post("/api/auth/login", json={"email": email.upper(), "password": "password123"})
    assert r.status_code == 200
    token = r.json()["access_token"]

    r = client.get("/api/auth/me", headers=auth(token))
    assert r.status_code == 200
    assert r.json()["email"] == email
    assert r.json()["role"] == "customer"


def test_register_cannot_choose_role(client):
    r = _register(client, role="admin")
    assert r.status_code == 201
    assert r.json()["role"] == "customer"


def test_duplicate_email_409(client):
    email = _email()
    assert _register(client, email).status_code == 201
    r = _register(client, email)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_TAKEN"


def test_validation_error_format(client):
    r = client.post("/api/auth/register", json={"email": "nope", "password": "short"})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert {d["field"] for d in body["details"]} >= {"email", "password", "name"}


def test_wrong_password_and_unknown_email_look_the_same(client):
    email = _email()
    _register(client, email)
    a = client.post("/api/auth/login", json={"email": email, "password": "wrong-password"})
    b = client.post("/api/auth/login", json={"email": _email(), "password": "whatever123"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_missing_and_bad_tokens_are_401(client):
    assert client.get("/api/auth/me").status_code == 401
    r = client.get("/api/auth/me", headers=auth("garbage"))
    assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_TOKEN"
    forged = jwt.encode({"sub": "x", "role": "admin", "exp": time.time() + 60}, "wrong", "HS256")
    assert client.get("/api/auth/me", headers=auth(forged)).status_code == 401


def test_expired_token(client):
    expired = jwt.encode(
        {"sub": "x", "role": "customer", "exp": time.time() - 10}, "test-secret", "HS256"
    )
    r = client.get("/api/auth/me", headers=auth(expired))
    assert r.status_code == 401 and r.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_role_guard_on_admin_route(client, admin_token):
    payload = {
        "email": _email(), "password": "password123", "name": "R1", "role": "rider", "capacity": 3,
    }
    assert client.post("/api/admin/users", json=payload).status_code == 401

    cust = _register(client).json()["access_token"]
    assert client.post("/api/admin/users", json=payload, headers=auth(cust)).status_code == 403

    r = client.post("/api/admin/users", json=payload, headers=auth(admin_token))
    assert r.status_code == 201 and r.json()["role"] == "rider"

    # created rider can log in
    r = client.post("/api/auth/login", json={"email": payload["email"], "password": "password123"})
    assert r.status_code == 200 and r.json()["role"] == "rider"


def test_admin_cannot_create_customer_or_restaurant_without_location(client, admin_token):
    base = {"email": _email(), "password": "password123", "name": "X"}
    r = client.post("/api/admin/users", json={**base, "role": "customer"}, headers=auth(admin_token))
    assert r.status_code == 422
    r = client.post("/api/admin/users", json={**base, "role": "restaurant"}, headers=auth(admin_token))
    assert r.status_code == 422


def test_eval_actors_shape_and_tokens(client):
    r = client.post(
        "/api/eval/actors",
        json={
            "riders": 5, "restaurants": 2, "customers": 3,
            "near": {"lat": 12.97, "lng": 77.59}, "rider_capacity": 2,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["riders"]) == 5 and len(body["restaurants"]) == 2 and len(body["customers"]) == 3
    assert set(body["riders"][0]) == {"id", "token", "capacity"}
    assert body["riders"][0]["capacity"] == 2
    assert set(body["restaurants"][0]) == {"id", "token"}

    rider = body["riders"][0]
    me = client.get("/api/auth/me", headers=auth(rider["token"])).json()
    assert me["id"] == rider["id"] and me["role"] == "rider"

    # actors have no password, so password login must fail
    r = client.post("/api/auth/login", json={"email": me["email"], "password": ""})
    assert r.status_code == 401


def test_eval_actors_100_riders_is_fast(client):
    t = time.time()
    r = client.post(
        "/api/eval/actors",
        json={"riders": 100, "restaurants": 10, "customers": 300, "near": {"lat": 1, "lng": 1}},
    )
    assert r.status_code == 200
    assert time.time() - t < 10
