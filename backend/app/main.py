"""ResolveIQ AI FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text

from app.config import get_settings
from app.core.limiter import limiter
from app.core.logging_config import setup_logging
from app.database import Base, SessionLocal, engine
from app.models.entities import SystemSetting
from app.routes import admin, analytics, auth, chat, customers, demo, feedback, memory, tickets
from app.services.llm_service import llm_service
from app.services.seed_service import seed_database

settings = get_settings()
logger = setup_logging(settings.DEBUG)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production_security()
    logger.info("Initializing ResolveIQ AI database and demo seed...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        rows = {s.key: s.value for s in db.query(SystemSetting).all()}
        llm_service.set_runtime_config(
            model=rows.get("groq_model") or None,
            temperature=float(rows["temperature"]) if "temperature" in rows else None,
            persona=rows.get("system_persona") or None,
        )
    finally:
        db.close()
    yield
    logger.info("Shutting down ResolveIQ AI backend.")


app = FastAPI(
    title="ResolveIQ AI API",
    description="Intelligent Customer Support Agent That Never Forgets — powered by Hindsight by Vectorize & Groq.",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again."},
    )


@app.get("/api/health", tags=["Health"])
async def health_check():
    db_status = "ok"
    http_status = 200
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Health check database ping failed: %s", exc)
        db_status = "error"
        http_status = 503

    payload = {
        "status": "ok" if db_status == "ok" else "degraded",
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "database": db_status,
    }
    return JSONResponse(status_code=http_status, content=payload)


app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(chat.router)
app.include_router(memory.router)
app.include_router(tickets.router)
app.include_router(feedback.router)
app.include_router(analytics.router)
app.include_router(admin.router)
app.include_router(demo.router)
