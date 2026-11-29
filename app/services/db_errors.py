from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError


def is_unique_violation(error: IntegrityError, constraint_name: str) -> bool:
    return (
        isinstance(error.orig, UniqueViolation)
        and error.orig.diag.constraint_name == constraint_name
    )
