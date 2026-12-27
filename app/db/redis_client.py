# Not Implemented
# from redis.asyncio import BlockingConnectionPool, Redis

# from app.config import get_settings

# _client: Redis | None = get_settings()


# def get_redis() -> Redis:
#     """Shared async Redis client. Also usable as a FastAPI dependency.

#     BlockingConnectionPool makes a burst of requests wait briefly for a free connection
#     instead of failing with "Too many connections".
#     """
#     global _client
#     if _client is None:
#         pool = BlockingConnectionPool.from_url(
#             get_settings().redis_url,
#             max_connections=50,
#             timeout=10,
#             decode_responses=True,
#         )
#         _client = Redis(connection_pool=pool)
#     return _client


# async def close_redis() -> None:
#     global _client
#     if _client is not None:
#         await _client.aclose()
#         _client = None
