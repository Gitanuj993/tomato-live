import os
import tempfile

import atexit
import shutil
import socket
import subprocess
import time as _time

import redis as _sync_redis


def _start_redis() -> str | None:
    """Run a throwaway redis-server for the test session (no Docker needed)."""
    exe = shutil.which("redis-server")
    if not exe:
        return None
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(
        [exe, "--port", str(port), "--bind", "127.0.0.1", "--save", "", "--appendonly", "no"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    atexit.register(proc.terminate)
    url = f"redis://127.0.0.1:{port}/0"
    for _ in range(50):
        try:
            _sync_redis.from_url(url).ping()
            return url
        except Exception:
            _time.sleep(0.1)
    return None


# Must be set before the app (and its DB engine) is imported.
_db = os.path.join(tempfile.mkdtemp(), "test.db")
REDIS_URL = os.environ.get("TEST_REDIS_URL") or _start_redis()
if REDIS_URL:
    os.environ["REDIS_URL"] = REDIS_URL
os.environ["RUN_BACKGROUND_TASKS"] = "false"  # tests call the sweeper directly
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_db}"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["EVAL_ENABLED"] = "true"
os.environ["ADMIN_EMAIL"] = "admin@test.local"
os.environ["ADMIN_PASSWORD"] = "admin-password-1"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs lifespan: creates tables, seeds admin
        yield c


@pytest.fixture(scope="session")
def admin_token(client):
    r = client.post(
        "/api/auth/login",
        json={"email": "admin@test.local", "password": "admin-password-1"},
    )
    return r.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def pay_order(client, order_id: str, amount: float, event_id: str | None = None):
    """Send a correctly signed payment.succeeded webhook, like the mock provider would."""
    import json
    import uuid

    from app.config import get_settings
    from app.services.payment_service import sign_webhook

    raw = json.dumps(
        {
            "id": event_id or f"evt_{uuid.uuid4().hex}",
            "type": "payment.succeeded",
            "data": {"order_id": order_id, "amount": amount},
        }
    ).encode()
    return client.post(
        "/api/payments/webhook",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Signature": sign_webhook(get_settings().webhook_secret, raw),
        },
    )


@pytest.fixture(scope="session")
def sync_redis():
    """A plain synchronous Redis connection for seeding and inspecting state in tests."""
    if not REDIS_URL:
        pytest.skip("redis-server not available")
    r = _sync_redis.from_url(REDIS_URL, decode_responses=True)
    yield r
    r.close()
