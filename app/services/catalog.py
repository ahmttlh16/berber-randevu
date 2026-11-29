from collections.abc import Sequence

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Service
from app.schemas.service import ServiceCreate, ServiceUpdate
from app.services.db_errors import is_unique_violation

SERVICE_NAME_UNIQUE_CONSTRAINT = "uq_services_name"
SERVICE_NOT_FOUND = "Hizmet bulunamadı"


def list_services(
    session: Session, include_inactive: bool = False
) -> Sequence[Service]:
    query = select(Service).order_by(col(Service.name), col(Service.id))
    if not include_inactive:
        query = query.where(col(Service.is_active).is_(True))
    return session.exec(query).all()


def get_active_service(session: Session, service_id: int) -> Service:
    service = session.get(Service, service_id)
    if service is None or not service.is_active:
        raise NotFoundError(SERVICE_NOT_FOUND)
    return service


def create_service(session: Session, data: ServiceCreate) -> Service:
    service = Service(**data.model_dump())
    session.add(service)
    return _commit_service(session, service)


def update_service(
    session: Session, service_id: int, data: ServiceUpdate
) -> Service:
    """Hizmeti günceller. Mevcut randevuların süresi ve fiyatı değişmez."""
    service = _get_service(session, service_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(service, field, value)
    return _commit_service(session, service)


def deactivate_service(session: Session, service_id: int) -> None:
    """Hizmeti yeni randevulara kapatır. Mevcut randevular iptal edilmez."""
    service = _get_service(session, service_id)
    service.is_active = False
    session.commit()


def _get_service(session: Session, service_id: int) -> Service:
    service = session.get(Service, service_id)
    if service is None:
        raise NotFoundError(SERVICE_NOT_FOUND)
    return service


def _commit_service(session: Session, service: Service) -> Service:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if is_unique_violation(exc, SERVICE_NAME_UNIQUE_CONSTRAINT):
            raise ConflictError("Bu adda bir hizmet zaten var") from None
        raise
    session.refresh(service)
    return service
