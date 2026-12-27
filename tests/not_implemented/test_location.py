import asyncio
import time

import pytest
from redis.asyncio import Redis

from app.services import location_service as loc
from tests.not_implemented.conftest import REDIS_URL, auth

pytestmark = pytest.mark.skipif(not REDIS_URL, reason="redis-server not available")


def make_riders(client, n, lat, lng):
    r = client.post(
        "/api/eval/actors",
        json={"riders": n, "restaurants": 0, "customers": 0, "near": {"lat": lat, "lng": lng}},
    )
    return r.json()["riders"]


def ping(client, rider, lat, lng, token=None):
    return client.post(
        f"/api/riders/{rider['id']}/location",
        json={"lat": lat, "lng": lng},
        headers=auth(token or rider["token"]),
    )


def nearby(client, admin_token, lat, lng, radius=1000, limit=20):
    r = client.get(
        "/api/admin/riders/nearby",
        params={"lat": lat, "lng": lng, "radius_m": radius, "limit": limit},
        headers=auth(admin_token),
    )
    assert r.status_code == 200, r.text
    return r.json()


def run_with_redis(fn):
    """Run an async function against Redis in its own event loop."""

    async def go():
        r = Redis.from_url(REDIS_URL, decode_responses=True)
        try:
            return await fn(r)
        finally:
            await r.aclose()

    return asyncio.run(go())


# ---- writing pings ----------------------------------------------------------

def test_ping_stores_position_and_timestamp(client, sync_redis):
    (rider,) = make_riders(client, 1, 10, 10)
    assert ping(client, rider, 10.5, 20.5).status_code == 204

    lng, lat = sync_redis.geopos(loc.GEO_KEY, rider["id"])[0]
    assert lat == pytest.approx(10.5, abs=1e-4) and lng == pytest.approx(20.5, abs=1e-4)
    assert abs(sync_redis.zscore(loc.SEEN_KEY, rider["id"]) - time.time()) < 5


def test_ping_overwrites_previous_position(client, sync_redis):
    (rider,) = make_riders(client, 1, 11, 11)
    ping(client, rider, 11.1, 11.1)
    ping(client, rider, 11.2, 11.2)
    lng, lat = sync_redis.geopos(loc.GEO_KEY, rider["id"])[0]
    assert lat == pytest.approx(11.2, abs=1e-4)
    assert sync_redis.zcount(loc.SEEN_KEY, "-inf", "+inf") >= 1


def test_ping_authorization(client, admin_token):
    a, b = make_riders(client, 2, 12, 12)
    assert ping(client, a, 12, 12, token=b["token"]).status_code == 403  # someone else's id
    assert client.post(f"/api/riders/{a['id']}/location", json={"lat": 1, "lng": 1}).status_code == 401
    assert ping(client, a, 12, 12, token=admin_token).status_code == 204
    cust = client.post(
        "/api/auth/register", json={"email": "loc-cust@example.com", "password": "password123", "name": "C"}
    ).json()["access_token"]
    assert ping(client, a, 12, 12, token=cust).status_code == 403


@pytest.mark.parametrize(
    "lat,lng", [(89, 10), (-86, 10), (10, 181), (10, -181)]
)
def test_ping_validation(client, lat, lng):
    (rider,) = make_riders(client, 1, 13, 13)
    r = ping(client, rider, lat, lng)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


# ---- nearest-rider query ----------------------------------------------------

def test_nearest_is_sorted_and_respects_radius(client, admin_token):
    r1, r2, r3 = make_riders(client, 3, 20, 30)
    ping(client, r1, 20.000, 30.0)
    ping(client, r2, 20.005, 30.0)  # ~556 m north
    ping(client, r3, 20.050, 30.0)  # ~5.6 km north

    close = nearby(client, admin_token, 20, 30, radius=1000)
    assert [x["rider_id"] for x in close] == [r1["id"], r2["id"]]
    assert close[0]["distance_m"] < 5
    assert close[1]["distance_m"] == pytest.approx(556, abs=15)

    wide = nearby(client, admin_token, 20, 30, radius=10000)
    assert [x["rider_id"] for x in wide] == [r1["id"], r2["id"], r3["id"]]

    assert [x["rider_id"] for x in nearby(client, admin_token, 20, 30, radius=10000, limit=1)] == [r1["id"]]


def test_nearby_endpoint_is_admin_only(client):
    cust = client.post(
        "/api/auth/register", json={"email": "loc-cust2@example.com", "password": "password123", "name": "C"}
    ).json()["access_token"]
    r = client.get("/api/admin/riders/nearby", params={"lat": 1, "lng": 1}, headers=auth(cust))
    assert r.status_code == 403


def test_eval_riders_start_online_near_the_requested_point(client, admin_token):
    riders = make_riders(client, 3, -30, 60)
    found = nearby(client, admin_token, -30, 60, radius=2000)
    assert {x["rider_id"] for x in found} == {r["id"] for r in riders}


# ---- offline detection ------------------------------------------------------

def test_silent_rider_is_excluded_immediately_and_swept_later(client, admin_token, sync_redis):
    stale, fresh = make_riders(client, 2, 40, 50)
    ping(client, stale, 40.001, 50.0)
    ping(client, fresh, 40.002, 50.0)
    assert len(nearby(client, admin_token, 40, 50)) == 2

    # The stale rider last pinged 61 seconds ago.
    sync_redis.zadd(loc.SEEN_KEY, {stale["id"]: time.time() - 61})

    # 1) The read path ignores them even though the sweeper has not run yet.
    assert [x["rider_id"] for x in nearby(client, admin_token, 40, 50)] == [fresh["id"]]
    assert sync_redis.zscore(loc.GEO_KEY, stale["id"]) is not None  # still stored

    # 2) The sweeper then removes them from both structures; the fresh rider stays.
    assert run_with_redis(loc.sweep_offline) >= 1
    assert sync_redis.zscore(loc.GEO_KEY, stale["id"]) is None
    assert sync_redis.zscore(loc.SEEN_KEY, stale["id"]) is None
    assert sync_redis.zscore(loc.SEEN_KEY, fresh["id"]) is not None

    # 3) Pinging again brings them straight back.
    ping(client, stale, 40.001, 50.0)
    assert {x["rider_id"] for x in nearby(client, admin_token, 40, 50)} == {stale["id"], fresh["id"]}


def test_offline_boundary_is_sixty_seconds(client, admin_token, sync_redis):
    just_in, just_out = make_riders(client, 2, 45, 55)
    ping(client, just_in, 45.001, 55.0)
    ping(client, just_out, 45.002, 55.0)
    sync_redis.zadd(loc.SEEN_KEY, {just_in["id"]: time.time() - 58})
    sync_redis.zadd(loc.SEEN_KEY, {just_out["id"]: time.time() - 62})
    assert [x["rider_id"] for x in nearby(client, admin_token, 45, 55)] == [just_in["id"]]


def test_is_online_helper(client, sync_redis):
    (rider,) = make_riders(client, 1, 46, 56)
    ping(client, rider, 46, 56)
    assert run_with_redis(lambda r: loc.is_online(r, rider["id"])) is True
    sync_redis.zadd(loc.SEEN_KEY, {rider["id"]: time.time() - 120})
    assert run_with_redis(lambda r: loc.is_online(r, rider["id"])) is False
    assert run_with_redis(lambda r: loc.is_online(r, "never-seen")) is False


# ---- write throughput -------------------------------------------------------

def test_bulk_pings_are_cheap(sync_redis):
    pings = [(f"bench-{i}", 50 + (i % 100) * 1e-4, 60 + (i // 100) * 1e-4) for i in range(2000)]

    async def go(_unused):
        # Same pool settings as the app, hit with 2000 concurrent single pings.
        import app.db.redis_client as app_redis

        app_redis._client = None
        r = app_redis.get_redis()
        try:
            start = time.perf_counter()
            await asyncio.gather(*[loc.record_ping(r, *p) for p in pings])
            return time.perf_counter() - start
        finally:
            await app_redis.close_redis()

    elapsed = run_with_redis(go)
    assert elapsed < 5, f"2000 pings took {elapsed:.2f}s"
    sync_redis.zrem(loc.GEO_KEY, *[p[0] for p in pings])
    sync_redis.zrem(loc.SEEN_KEY, *[p[0] for p in pings])
