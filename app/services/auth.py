from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.exceptions import (
    AuthenticationError,
    ConflictError,
    PermissionDeniedError,
)
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_dummy_hash,
    hash_password,
    verify_password,
)
from app.models import User, UserRole
from app.schemas.user import UserCreate
from app.services.db_errors import is_unique_violation

EMAIL_UNIQUE_CONSTRAINT = "uq_users_email"


def build_user(data: UserCreate, role: UserRole) -> User:
    return User(
        email=data.email,
        full_name=data.full_name,
        phone=data.phone,
        hashed_password=hash_password(data.password.get_secret_value()),
        role=role,
    )


def register_customer(session: Session, data: UserCreate) -> User:
    user = build_user(data, UserRole.CUSTOMER)
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if is_unique_violation(exc, EMAIL_UNIQUE_CONSTRAINT):
            raise ConflictError("Bu e-posta adresi zaten kayıtlı") from None
        raise
    session.refresh(user)
    return user


def login(session: Session, email: str, password: str) -> str:
    """Bilgiler doğruysa erişim token'ı döndürür."""
    user: User | None = None
    if "\x00" not in email:  # PostgreSQL NUL karakteri içeren metni kabul etmez.
        user = session.exec(
            select(User).where(User.email == email.strip().lower())
        ).first()

    # Yanıt süresi e-postanın kayıtlı olduğunu belli etmesin diye her durumda
    # bir hash doğrulanır.
    hashed_password = user.hashed_password if user else get_dummy_hash()
    password_matches = verify_password(password, hashed_password)
    if user is None or not password_matches or not user.is_active:
        raise AuthenticationError("E-posta veya şifre hatalı")
    assert user.id is not None
    return create_access_token(user.id)


def get_user_from_token(session: Session, token: str | None) -> User:
    """Hesabın aktifliği ve rolü token'dan değil, her istekte veritabanından okunur."""
    if token is None:
        raise AuthenticationError("Bu işlem için giriş yapmalısınız")
    user = session.get(User, decode_access_token(token))
    if user is None or not user.is_active:
        raise AuthenticationError
    return user


def ensure_customer(user: User) -> None:
    if user.role != UserRole.CUSTOMER:
        raise PermissionDeniedError("Randevuyu yalnızca müşteriler oluşturabilir")


def ensure_admin(user: User) -> None:
    if user.role != UserRole.ADMIN:
        raise PermissionDeniedError
