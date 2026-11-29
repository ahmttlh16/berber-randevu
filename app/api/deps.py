from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from app.core.database import get_session
from app.models import User
from app.schemas.common import RecordId
from app.services import auth as auth_service

# auto_error kapalı: eksik token hatasını servis Türkçe mesajla verir.
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login", auto_error=False
)

SessionDep = Annotated[Session, Depends(get_session)]
TokenDep = Annotated[str | None, Depends(oauth2_scheme)]
PathId = RecordId


def get_current_user(session: SessionDep, token: TokenDep) -> User:
    return auth_service.get_user_from_token(session, token)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    auth_service.ensure_admin(user)
    return user


def require_customer(user: CurrentUser) -> User:
    auth_service.ensure_customer(user)
    return user


CurrentCustomer = Annotated[User, Depends(require_customer)]


def get_include_inactive(
    session: SessionDep,
    token: TokenDep,
    include_inactive: Annotated[
        bool, Query(description="Pasif kayıtları da listeler (yalnızca admin)")
    ] = False,
) -> bool:
    # Token yalnızca pasif kayıtlar istenirse kontrol edilir, normal liste herkese açıktır.
    if include_inactive:
        auth_service.ensure_admin(auth_service.get_user_from_token(session, token))
    return include_inactive


IncludeInactive = Annotated[bool, Depends(get_include_inactive)]
