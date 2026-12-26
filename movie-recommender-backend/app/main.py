"""FastAPI application: middleware, error handling and routers."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import get_settings
from app.core.dependencies import DbSession
from app.core.errors import register_error_handlers
from app.recommenders.registry import get_recommender, recommender_status
from app.routers import (
    auth,
    favorites,
    genres,
    ratings,
    recommendations,
    titles,
    users,
    watchlist,
)
from app.schemas.common import HealthResponse

logger = logging.getLogger("uvicorn.error")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if settings.uses_example_key:
        logger.warning("JWT_SECRET_KEY is the public example value. Use it only on your computer.")
    get_recommender()  # load the algorithm now, not during the first request
    yield


app = FastAPI(
    title="Movie Recommender API",
    description="Movies and series: catalogue, ratings, lists and recommendations.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)

for module in (
    auth, users, titles, genres, ratings, watchlist, favorites, recommendations
):  # fmt: skip
    app.include_router(module.router)


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health(db: DbSession):
    """Check the API, the database and the recommendation algorithm."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "recommender": recommender_status()}
