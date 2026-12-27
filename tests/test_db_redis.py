
import pytest

from app.db.redis_client import get_redis


@pytest.mark.asyncio
async def test_redis_connection():
    redis = get_redis()

    response = await redis.ping()

    assert response is True
