from psycopg.errors import DeadlockDetected, ExclusionViolation, UniqueViolation
from sqlalchemy.exc import IntegrityError, OperationalError


def is_unique_violation(error: IntegrityError, constraint_name: str) -> bool:
    return (
        isinstance(error.orig, UniqueViolation)
        and error.orig.diag.constraint_name == constraint_name
    )


def is_exclusion_violation(error: IntegrityError, constraint_name: str) -> bool:
    return (
        isinstance(error.orig, ExclusionViolation)
        and error.orig.diag.constraint_name == constraint_name
    )


def is_deadlock(error: OperationalError) -> bool:
    return isinstance(error.orig, DeadlockDetected)
