# not implemented

# """Rider locations in Redis.

# Two keys:
#   riders:geo       GEO set    member = rider id, position = latest lat/lng
#   riders:lastseen  sorted set member = rider id, score  = unix time of the latest ping

# A ping is one MULTI/EXEC round trip (GEOADD + ZADD): O(log N) in memory, no SQL.
# A rider is ONLINE if they pinged within the last `rider_offline_seconds`.
# """
# import time
# from dataclasses import dataclass

# from redis.asyncio import Redis

# from app.config import get_settings

# GEO_KEY = "riders:geo"
# SEEN_KEY = "riders:lastseen"

# # Redis GEO cannot store latitudes beyond this (Web Mercator limit).
# MAX_LAT = 85.05112878

# # Runs atomically inside Redis, so a rider who pings while the sweep is running can never
# # be removed by mistake: the script either sees the old timestamp or the new one.
# _SWEEP_LUA = """
# local stale = redis.call('ZRANGEBYSCORE', KEYS[2], '-inf', ARGV[1], 'LIMIT', 0, ARGV[2])
# if #stale > 0 then
#   redis.call('ZREM', KEYS[1], unpack(stale))
#   redis.call('ZREM', KEYS[2], unpack(stale))
# end
# return stale
# """


# @dataclass(frozen=True)
# class NearbyRider:
#     rider_id: str
#     distance_m: float


# async def record_ping(
#     r: Redis, rider_id: str, lat: float, lng: float, now: float | None = None
# ) -> None:
#     await record_pings(r, [(rider_id, lat, lng)], now)


# async def record_pings(
#     r: Redis, pings: list[tuple[str, float, float]], now: float | None = None
# ) -> None:
#     """Write many pings in one round trip (used by the eval hook and the simulator)."""
#     ts = time.time() if now is None else now
#     async with r.pipeline(transaction=True) as p:
#         for rider_id, lat, lng in pings:
#             p.geoadd(GEO_KEY, (lng, lat, rider_id))
#             p.zadd(SEEN_KEY, {rider_id: ts})
#         await p.execute()


# async def nearest_riders(
#     r: Redis,
#     lat: float,
#     lng: float,
#     radius_m: float,
#     limit: int = 20,
#     now: float | None = None,
# ) -> list[NearbyRider]:
#     """ONLINE riders within `radius_m`, nearest first.

#     Staleness is checked here at read time, so correctness never depends on how recently
#     the sweeper ran.
#     """
#     current = time.time() if now is None else now
#     cutoff = current - get_settings().rider_offline_seconds

#     # Over-fetch: some candidates may be stale and get filtered out below.
#     found = await r.geosearch(
#         GEO_KEY,
#         longitude=lng,
#         latitude=lat,
#         radius=radius_m,
#         unit="m",
#         sort="ASC",
#         count=limit * 3,
#         withdist=True,
#     )
#     if not found:
#         return []

#     ids = [member for member, _ in found]
#     seen = await r.zmscore(SEEN_KEY, ids)
#     online = [
#         NearbyRider(rider_id=member, distance_m=float(dist))
#         for (member, dist), ts in zip(found, seen)
#         if ts is not None and ts >= cutoff
#     ]
#     return online[:limit]


# async def get_position(r: Redis, rider_id: str) -> tuple[float, float] | None:
#     """Latest (lat, lng) of a rider, or None if unknown/offline-swept."""
#     pos = await r.geopos(GEO_KEY, rider_id)
#     if not pos or pos[0] is None:
#         return None
#     lng, lat = pos[0]
#     return lat, lng


# async def is_online(r: Redis, rider_id: str, now: float | None = None) -> bool:
#     current = time.time() if now is None else now
#     ts = await r.zscore(SEEN_KEY, rider_id)
#     return ts is not None and ts >= current - get_settings().rider_offline_seconds


# async def sweep_offline(r: Redis, now: float | None = None, batch: int = 1000) -> int:
#     """Remove riders silent for longer than the offline window. Returns how many."""
#     current = time.time() if now is None else now
#     cutoff = current - get_settings().rider_offline_seconds
#     removed = 0
#     while True:
#         stale = await r.eval(_SWEEP_LUA, 2, GEO_KEY, SEEN_KEY, cutoff, batch)
#         removed += len(stale)
#         if len(stale) < batch:
#             return removed
