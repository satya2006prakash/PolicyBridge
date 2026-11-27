"""
PolicyBridge AI — Role-based access control
Provides FastAPI dependencies for requiring specific roles.
"""
from typing import List
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user_payload
from app.db.session import get_db


class UserRole:
    ADMIN = "admin"
    ANALYST = "analyst"
    REVIEWER = "reviewer"

    ALL = [ADMIN, ANALYST, REVIEWER]


def require_roles(allowed_roles: List[str]):
    """
    FastAPI dependency factory. Returns a dependency that enforces
    the caller has one of the allowed roles.
    """
    def _check(payload: dict = Depends(get_current_user_payload)):
        role = payload.get("role")
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(allowed_roles)}",
            )
        return payload
    return _check


require_admin = require_roles([UserRole.ADMIN])
require_analyst_or_above = require_roles([UserRole.ADMIN, UserRole.ANALYST])
require_reviewer_or_above = require_roles([UserRole.ADMIN, UserRole.REVIEWER])
require_any_role = require_roles(UserRole.ALL)
