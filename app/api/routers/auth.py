from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import SessionDep
from app.api.errors import error_responses
from app.schemas.auth import TokenResponse
from app.schemas.user import UserCreate, UserRead
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422),
)
def register(data: UserCreate, session: SessionDep) -> UserRead:
    return UserRead.model_validate(auth_service.register_customer(session, data))


@router.post("/login", responses=error_responses(401, 422))
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDep
) -> TokenResponse:
    """`username` alanına e-posta adresi yazılır."""
    token = auth_service.login(session, form.username, form.password)
    return TokenResponse(access_token=token)
