from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.api.errors import error_responses
from app.schemas.user import UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", responses=error_responses(401))
def read_me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)
