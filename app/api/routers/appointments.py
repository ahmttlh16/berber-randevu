from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentCustomer, CurrentUser, PathId, SessionDep
from app.api.errors import error_responses
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentFilters,
    AppointmentRead,
)
from app.services import appointment as appointment_service

router = APIRouter(
    prefix="/appointments",
    tags=["appointments"],
    responses=error_responses(401),
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(403, 404, 409, 422),
)
def create_appointment(
    data: AppointmentCreate, customer: CurrentCustomer, session: SessionDep
) -> AppointmentRead:
    return AppointmentRead.model_validate(
        appointment_service.create_appointment(session, customer, data)
    )


@router.get("", responses=error_responses(403, 422))
def list_appointments(
    filters: Annotated[AppointmentFilters, Query()],
    user: CurrentUser,
    session: SessionDep,
) -> list[AppointmentRead]:
    """Müşteri kendi randevularını, admin bütün randevuları görür."""
    appointments = appointment_service.list_appointments(session, user, filters)
    return [AppointmentRead.model_validate(item) for item in appointments]


@router.get("/{appointment_id}", responses=error_responses(404, 422))
def get_appointment(
    appointment_id: PathId, user: CurrentUser, session: SessionDep
) -> AppointmentRead:
    return AppointmentRead.model_validate(
        appointment_service.get_appointment(session, user, appointment_id)
    )


@router.post("/{appointment_id}/cancel", responses=error_responses(404, 409, 422))
def cancel_appointment(
    appointment_id: PathId, user: CurrentUser, session: SessionDep
) -> AppointmentRead:
    """Randevuyu silmez, iptal edildi olarak işaretler."""
    return AppointmentRead.model_validate(
        appointment_service.cancel_appointment(session, user, appointment_id)
    )
