from fastapi import APIRouter

from app.api.deps import SessionDep
from app.api.errors import error_responses
from app.schemas.health import HealthResponse
from app.services import health as health_service

router = APIRouter(tags=["health"])


@router.get("/health", responses=error_responses(503))
def health(session: SessionDep) -> HealthResponse:
    health_service.check_database(session)
    return HealthResponse()
