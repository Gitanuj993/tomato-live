# not implementeed
# """Periodic housekeeping. Runs inside the web process (see lifespan in main.py).

# M4: drop riders who stopped pinging.
# M5 will add: expire offers after 30s and retry orders that found no rider.
# """
# import asyncio
# import logging

# from app.config import get_settings
# from app.db.redis_client import get_redis
# from app.services import location_service

# log = logging.getLogger("tomato.sweeper")


# async def sweep_once() -> None:
#     removed = await location_service.sweep_offline(get_redis())
#     if removed:
#         log.info("marked %d rider(s) offline", removed)


# async def run_sweeper() -> None:
#     interval = get_settings().sweeper_interval_seconds
#     while True:
#         try:
#             await sweep_once()
#         except asyncio.CancelledError:
#             raise
#         except Exception:
#             # A Redis blip must not kill the loop.
#             log.exception("sweeper iteration failed")
#         await asyncio.sleep(interval)
