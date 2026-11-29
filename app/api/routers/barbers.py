from fastapi import APIRouter, Depends, status

from app.api.deps import IncludeInactive, PathId, SessionDep, require_admin
from app.schemas.barber import (
    BarberCreate,
    BarberDetail,
    BarberRead,
    BarberUpdate,
    TimeOffCreate,
    TimeOffRead,
    WorkingHoursReplace,
)
from app.services import barber as barber_service

public_router = APIRouter(prefix="/barbers", tags=["barbers"])
# Bu router'a eklenen her endpoint admin yetkisi ister.
admin_router = APIRouter(
    prefix="/barbers",
    tags=["barbers (admin)"],
    dependencies=[Depends(require_admin)],
)


@public_router.get("")
def list_barbers(
    session: SessionDep, include_inactive: IncludeInactive
) -> list[BarberRead]:
    barbers = barber_service.list_barbers(session, include_inactive)
    return [BarberRead.model_validate(barber) for barber in barbers]


@public_router.get("/{barber_id}")
def get_barber(barber_id: PathId, session: SessionDep) -> BarberDetail:
    return BarberDetail.model_validate(
        barber_service.get_active_barber(session, barber_id)
    )


@admin_router.post("", status_code=status.HTTP_201_CREATED)
def create_barber(data: BarberCreate, session: SessionDep) -> BarberDetail:
    return BarberDetail.model_validate(barber_service.create_barber(session, data))


@admin_router.patch("/{barber_id}")
def update_barber(
    barber_id: PathId, data: BarberUpdate, session: SessionDep
) -> BarberDetail:
    return BarberDetail.model_validate(
        barber_service.update_barber(session, barber_id, data)
    )


@admin_router.delete("/{barber_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_barber(barber_id: PathId, session: SessionDep) -> None:
    """Berberi silmez, pasifleştirir."""
    barber_service.deactivate_barber(session, barber_id)


@admin_router.put("/{barber_id}/working-hours")
def replace_working_hours(
    barber_id: PathId, data: WorkingHoursReplace, session: SessionDep
) -> BarberDetail:
    """Haftalık programın tamamını değiştirir."""
    return BarberDetail.model_validate(
        barber_service.replace_working_hours(session, barber_id, data)
    )


@admin_router.get("/{barber_id}/time-off")
def list_time_offs(barber_id: PathId, session: SessionDep) -> list[TimeOffRead]:
    time_offs = barber_service.list_time_offs(session, barber_id)
    return [TimeOffRead.model_validate(time_off) for time_off in time_offs]


@admin_router.post("/{barber_id}/time-off", status_code=status.HTTP_201_CREATED)
def add_time_off(
    barber_id: PathId, data: TimeOffCreate, session: SessionDep
) -> TimeOffRead:
    return TimeOffRead.model_validate(
        barber_service.add_time_off(session, barber_id, data)
    )


@admin_router.delete(
    "/{barber_id}/time-off/{time_off_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_time_off(
    barber_id: PathId, time_off_id: PathId, session: SessionDep
) -> None:
    barber_service.delete_time_off(session, barber_id, time_off_id)
