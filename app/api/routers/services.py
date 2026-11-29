from fastapi import APIRouter, Depends, status

from app.api.deps import IncludeInactive, PathId, SessionDep, require_admin
from app.schemas.service import ServiceCreate, ServiceRead, ServiceUpdate
from app.services import catalog as catalog_service

public_router = APIRouter(prefix="/services", tags=["services"])
# Bu router'a eklenen her endpoint admin yetkisi ister.
admin_router = APIRouter(
    prefix="/services",
    tags=["services (admin)"],
    dependencies=[Depends(require_admin)],
)


@public_router.get("")
def list_services(
    session: SessionDep, include_inactive: IncludeInactive
) -> list[ServiceRead]:
    services = catalog_service.list_services(session, include_inactive)
    return [ServiceRead.model_validate(service) for service in services]


@public_router.get("/{service_id}")
def get_service(service_id: PathId, session: SessionDep) -> ServiceRead:
    return ServiceRead.model_validate(
        catalog_service.get_active_service(session, service_id)
    )


@admin_router.post("", status_code=status.HTTP_201_CREATED)
def create_service(data: ServiceCreate, session: SessionDep) -> ServiceRead:
    return ServiceRead.model_validate(catalog_service.create_service(session, data))


@admin_router.patch("/{service_id}")
def update_service(
    service_id: PathId, data: ServiceUpdate, session: SessionDep
) -> ServiceRead:
    return ServiceRead.model_validate(
        catalog_service.update_service(session, service_id, data)
    )


@admin_router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_service(service_id: PathId, session: SessionDep) -> None:
    """Hizmeti silmez, pasifleştirir."""
    catalog_service.deactivate_service(session, service_id)
