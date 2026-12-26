"""Application errors and how each one becomes an HTTP response.

Services raise these errors without knowing about HTTP. Every response has a
readable "detail" text, so the frontend can handle all errors the same way.
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, OperationalError

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    headers: dict[str, str] | None = None

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class BadRequestError(AppError):
    status_code = status.HTTP_400_BAD_REQUEST


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT


def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, exc.status_code, exc.headers)


def _handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {
            # Skip "body" or "query", keep the field the client sent.
            "field": ".".join(str(part) for part in error["loc"][1:]) or str(error["loc"][0]),
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse({"detail": "Some fields are not valid", "errors": errors}, 422)


def _handle_data_error(_: Request, exc: DataError) -> JSONResponse:
    logger.warning("PostgreSQL rejected a value: %s", exc.orig)
    return JSONResponse({"detail": "The request contains a value that cannot be stored"}, 400)


def _handle_database_down(_: Request, exc: OperationalError) -> JSONResponse:
    logger.error("Database problem: %s", exc.orig)
    return JSONResponse({"detail": "The database is not available, try again shortly"}, 503)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(DataError, _handle_data_error)
    app.add_exception_handler(OperationalError, _handle_database_down)
