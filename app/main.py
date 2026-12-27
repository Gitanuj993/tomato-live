import logging
import uuid

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, eval as eval_api, orders, payments, riders, support, tracking
from app.config import get_settings
from app.core.errors import register_error_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("tomato")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Order dispatch and live tracking backend.",
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    register_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        # expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response

    @app.get("/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    @app.get("/", tags=["meta"])
    async def home():
        return {"message": "API is running"}
    

    @app.get("/ready", tags=["meta"])
    async def ready():
        # M0 stub: later checks Postgres and Redis connectivity.
        return {"status": "ready"}

    api = APIRouter(prefix="/api")
    api.include_router(auth.router)
    api.include_router(orders.router)
    # api.include_router(tracking.router)
    # api.include_router(riders.router)
    # api.include_router(payments.router)
    # api.include_router(support.router)
    api.include_router(eval_api.router)
    app.include_router(api)

    return app


app = create_app()