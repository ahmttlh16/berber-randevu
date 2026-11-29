from fastapi import APIRouter

from app.api.deps import SessionDep
from app.schemas.health import HealthResponse
from app.services import health as health_service

router = APIRouter(tags=["health"])


@router.get("/health")
def health(session: SessionDep) -> HealthResponse:
    health_service.check_database(session)
    return HealthResponse()
