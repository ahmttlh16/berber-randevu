from fastapi import APIRouter, Depends, status

from app.api.deps import IncludeInactive, PathId, SessionDep, require_admin
from app.api.errors import error_responses
from app.schemas.service import ServiceCreate, ServiceRead, ServiceUpdate
from app.services import catalog as catalog_service

public_router = APIRouter(prefix="/services", tags=["services"])
# Bu router'a eklenen her endpoint admin yetkisi ister.
admin_router = APIRouter(
    prefix="/services",
    tags=["services (admin)"],
    dependencies=[Depends(require_admin)],
    responses=error_responses(401, 403),
)


@public_router.get("", responses=error_responses(401, 403, 422))
def list_services(
    session: SessionDep, include_inactive: IncludeInactive
) -> list[ServiceRead]:
    services = catalog_service.list_services(session, include_inactive)
    return [ServiceRead.model_validate(service) for service in services]


@public_router.get("/{service_id}", responses=error_responses(404, 422))
def get_service(service_id: PathId, session: SessionDep) -> ServiceRead:
    return ServiceRead.model_validate(
        catalog_service.get_active_service(session, service_id)
    )


@admin_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422),
)
def create_service(data: ServiceCreate, session: SessionDep) -> ServiceRead:
    return ServiceRead.model_validate(catalog_service.create_service(session, data))


@admin_router.patch("/{service_id}", responses=error_responses(404, 409, 422))
def update_service(
    service_id: PathId, data: ServiceUpdate, session: SessionDep
) -> ServiceRead:
    return ServiceRead.model_validate(
        catalog_service.update_service(session, service_id, data)
    )


@admin_router.delete(
    "/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(404, 422),
)
def deactivate_service(service_id: PathId, session: SessionDep) -> None:
    """Hizmeti silmez, pasifleştirir."""
    catalog_service.deactivate_service(session, service_id)
