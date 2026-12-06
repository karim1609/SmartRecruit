from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database.connection import (
    check_mongodb_connection,
    initialize_database,
    close_mongodb_connection,
)
from app.core.redis import get_redis_client, close_redis_client
from app.database.neo4j_client import close as close_neo4j_driver

from app.routes import (
    auth,
    users,
    candidates,
    recruiters,
    companies,
    job_offers,
    applications,
    admin,
    dashboard,
    matching,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    initialize_database()
    # Eagerly initialize Qdrant collection and backfill if empty
    try:
        from app.database.qdrant import initialize_qdrant_collection, get_qdrant_client
        initialize_qdrant_collection()
        qdrant = get_qdrant_client()
        coll_info = qdrant.get_collection(settings.QDRANT_COLLECTION)
        if coll_info.points_count == 0:
            from app.services.cv_service import cv_service
            cv_service.sync_and_index_all_candidates()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Qdrant collection init/sync on startup failed: %s", exc)

    # Eagerly initialize Redis connection pool
    try:
        get_redis_client().ping()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Redis ping on startup failed: %s", exc)

    # Optionally initialize Neo4j skill graph schema and backfill if empty
    try:
        from app.services.graph_service import graph_service
        if graph_service.is_enabled():
            graph_service.ensure_schema()
            stats = graph_service.get_stats()
            if stats.get("reachable") and stats.get("candidates", 0) == 0:
                graph_service.sync_all_from_mongo()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Neo4j graph init on startup failed: %s", exc)
    yield

    # Shutdown
    close_mongodb_connection()
    close_redis_client()
    close_neo4j_driver()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(candidates.router)
app.include_router(recruiters.router)
app.include_router(companies.router)
app.include_router(job_offers.router)
app.include_router(applications.router)
app.include_router(admin.router)
app.include_router(dashboard.router)
app.include_router(matching.router)


@app.get("/")
async def root():
    return {
        "message": "Welcome to SmartRecruit API",
        "version": settings.APP_VERSION,
        "status": "running",
    }


@app.get("/health")
async def health():
    try:
        check_mongodb_connection()

        return {
            "status": "healthy",
            "mongodb": "connected",
        }

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "unhealthy",
                "mongodb": "disconnected",
            },
        )