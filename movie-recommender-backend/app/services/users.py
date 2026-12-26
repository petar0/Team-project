from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.user import ProfileUpdate, UserCreate
from app.services.genres import get_genres_by_id


def _check_available(db: Session, data: ProfileUpdate, own_id: int | None = None) -> None:
    others = select(User.id).where(User.id != own_id) if own_id else select(User.id)
    if db.scalar(others.where(User.email == data.email)):
        raise ConflictError("This email is already registered")
    if db.scalar(others.where(func.lower(User.username) == func.lower(data.username))):
        raise ConflictError("This username is already taken")


def _commit_user(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        # Two requests passed the check at the same moment; the database decided.
        db.rollback()
        raise ConflictError("This email or username is already taken") from exc


def register(db: Session, data: UserCreate) -> User:
    _check_available(db, data)
    user = User(
        email=data.email,
        username=data.username,
        hashed_password=hash_password(data.password),
        is_admin=False,
    )
    db.add(user)
    _commit_user(db)
    return user


def login(db: Session, email: str, password: str) -> str:
    """Return an access token, with one message for every kind of wrong login."""
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not verify_password(password, user.hashed_password if user else None) or user is None:
        raise UnauthorizedError("Wrong email or password")
    return create_access_token(user.id)


def update_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    _check_available(db, data, own_id=user.id)
    user.email = data.email
    user.username = data.username
    _commit_user(db)
    return user


def set_preferences(db: Session, user: User, genre_ids: list[int]) -> User:
    user.preferred_genres = get_genres_by_id(db, genre_ids)
    db.commit()
    db.refresh(user, ["preferred_genres"])
    return user
