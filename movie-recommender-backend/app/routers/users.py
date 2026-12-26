from fastapi import APIRouter

from app.core.dependencies import CurrentUser, DbSession
from app.schemas.common import error_responses
from app.schemas.user import PreferencesOut, PreferencesUpdate, ProfileUpdate, UserOut
from app.services import users

router = APIRouter(prefix="/users/me", tags=["profile"], responses=error_responses(401))


@router.get("", response_model=UserOut)
def get_profile(user: CurrentUser):
    return user


@router.put("", response_model=UserOut, responses=error_responses(409))
def update_profile(data: ProfileUpdate, user: CurrentUser, db: DbSession):
    return users.update_profile(db, user, data)


@router.get("/preferences", response_model=PreferencesOut)
def get_preferences(user: CurrentUser):
    return {"genres": user.preferred_genres}


@router.put("/preferences", response_model=PreferencesOut, responses=error_responses(400))
def update_preferences(data: PreferencesUpdate, user: CurrentUser, db: DbSession):
    """Replace the favourite genres. An empty list removes all of them."""
    return {"genres": users.set_preferences(db, user, data.genre_ids).preferred_genres}
