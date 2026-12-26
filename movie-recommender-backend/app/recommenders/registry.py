"""Loads the algorithm named in the RECOMMENDER setting."""

import logging
from functools import lru_cache
from importlib import import_module

from app.core.config import get_settings
from app.recommenders.base import Recommender

logger = logging.getLogger(__name__)


@lru_cache
def get_recommender() -> Recommender | None:
    """Return the configured algorithm, or None to use the built-in one.

    A broken algorithm must not stop the whole API, so the error is logged and
    /health shows that loading failed.
    """
    path = get_settings().recommender
    if not path:
        return None
    try:
        module_name, class_name = path.split(":")
        return getattr(import_module(module_name), class_name)()
    except Exception:
        logger.exception("Could not load RECOMMENDER=%s, using the built-in one", path)
        return None


def recommender_status() -> str:
    path = get_settings().recommender
    if not path:
        return "built-in"
    return path if get_recommender() else f"failed to load {path}, using built-in"
