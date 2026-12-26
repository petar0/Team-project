from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.dependencies import DbSession
from app.schemas.common import error_responses
from app.schemas.user import TokenOut, UserCreate, UserOut
from app.services import users

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409),
)
def register(data: UserCreate, db: DbSession):
    """Create an account. The password is stored only as an Argon2 hash."""
    return users.register(db, data)


@router.post("/login", response_model=TokenOut, responses=error_responses(401))
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """Send form data, not JSON. Put the email in the `username` field."""
    return TokenOut(access_token=users.login(db, form.username, form.password))
