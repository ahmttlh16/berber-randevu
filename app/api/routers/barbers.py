from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import IncludeInactive, PathId, SessionDep, require_admin
from app.api.errors import error_responses
from app.schemas.availability import AvailabilityRead, SlotRead
from app.schemas.barber import (
    BarberCreate,
    BarberDetail,
    BarberRead,
    BarberUpdate,
    TimeOffCreate,
    TimeOffRead,
    WorkingHoursReplace,
)
from app.schemas.common import CalendarDate, RecordId
from app.services import availability as availability_service
from app.services import barber as barber_service

public_router = APIRouter(prefix="/barbers", tags=["barbers"])
# Bu router'a eklenen her endpoint admin yetkisi ister.
admin_router = APIRouter(
    prefix="/barbers",
    tags=["barbers (admin)"],
    dependencies=[Depends(require_admin)],
    responses=error_responses(401, 403),
)


@public_router.get("", responses=error_responses(401, 403, 422))
def list_barbers(
    session: SessionDep, include_inactive: IncludeInactive
) -> list[BarberRead]:
    barbers = barber_service.list_barbers(session, include_inactive)
    return [BarberRead.model_validate(barber) for barber in barbers]


@public_router.get("/{barber_id}", responses=error_responses(404, 422))
def get_barber(barber_id: PathId, session: SessionDep) -> BarberDetail:
    return BarberDetail.model_validate(
        barber_service.get_active_barber(session, barber_id)
    )


@public_router.get("/{barber_id}/availability", responses=error_responses(404, 422))
def get_availability(
    barber_id: PathId,
    day: Annotated[CalendarDate, Query(alias="date")],
    service_id: Annotated[RecordId, Query()],
    session: SessionDep,
) -> AvailabilityRead:
    """Seçilen hizmet için o günkü boş saatler. Saat ayırmaz."""
    slots = availability_service.list_available_slots(
        session, barber_id, service_id, day
    )
    return AvailabilityRead(
        barber_id=barber_id,
        service_id=service_id,
        date=day,
        slots=[SlotRead.model_validate(slot) for slot in slots],
    )


@admin_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(422),
)
def create_barber(data: BarberCreate, session: SessionDep) -> BarberDetail:
    return BarberDetail.model_validate(barber_service.create_barber(session, data))


@admin_router.patch("/{barber_id}", responses=error_responses(404, 422))
def update_barber(
    barber_id: PathId, data: BarberUpdate, session: SessionDep
) -> BarberDetail:
    return BarberDetail.model_validate(
        barber_service.update_barber(session, barber_id, data)
    )


@admin_router.delete(
    "/{barber_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(404, 409, 422),
)
def deactivate_barber(barber_id: PathId, session: SessionDep) -> None:
    """Berberi silmez, pasifleştirir."""
    barber_service.deactivate_barber(session, barber_id)


@admin_router.put("/{barber_id}/working-hours", responses=error_responses(404, 422))
def replace_working_hours(
    barber_id: PathId, data: WorkingHoursReplace, session: SessionDep
) -> BarberDetail:
    """Haftalık programın tamamını değiştirir."""
    return BarberDetail.model_validate(
        barber_service.replace_working_hours(session, barber_id, data)
    )


@admin_router.get("/{barber_id}/time-off", responses=error_responses(404, 422))
def list_time_offs(barber_id: PathId, session: SessionDep) -> list[TimeOffRead]:
    time_offs = barber_service.list_time_offs(session, barber_id)
    return [TimeOffRead.model_validate(time_off) for time_off in time_offs]


@admin_router.post(
    "/{barber_id}/time-off",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(404, 409, 422),
)
def add_time_off(
    barber_id: PathId, data: TimeOffCreate, session: SessionDep
) -> TimeOffRead:
    return TimeOffRead.model_validate(
        barber_service.add_time_off(session, barber_id, data)
    )


@admin_router.delete(
    "/{barber_id}/time-off/{time_off_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(404, 422),
)
def delete_time_off(
    barber_id: PathId, time_off_id: PathId, session: SessionDep
) -> None:
    barber_service.delete_time_off(session, barber_id, time_off_id)
