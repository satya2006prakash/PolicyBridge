"""
PolicyBridge AI — Users API (Admin only)
GET    /api/v1/users
POST   /api/v1/users
PATCH  /api/v1/users/{user_id}
PATCH  /api/v1/users/{user_id}/status
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import UserCreate, UserUpdate, UserStatusUpdate, UserResponse
from app.core.security import hash_password
from app.core.permissions import require_admin
from app.services.audit_service import audit_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=List[UserResponse])
def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db.query(User).offset(skip).limit(limit).all()


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate,
    payload: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.email == body.email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(
        name=body.name,
        email=body.email,
        password_hash=hash_password(body.password),
        role=body.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    audit_service.log(
        db, action="user_created", user_id=payload.get("sub"),
        entity_type="user", entity_id=user.id,
        metadata={"new_user_email": body.email, "role": body.role},
    )
    return user


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: str,
    body: UserUpdate,
    payload: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    changes = {}
    if body.name is not None:
        changes["name"] = body.name
        user.name = body.name
    if body.role is not None:
        changes["role"] = body.role
        user.role = body.role
    db.commit()
    db.refresh(user)
    audit_service.log(
        db, action="user_updated", user_id=payload.get("sub"),
        entity_type="user", entity_id=user_id, metadata=changes,
    )
    return user


@router.patch("/{user_id}/status", response_model=UserResponse)
def update_user_status(
    user_id: str,
    body: UserStatusUpdate,
    payload: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own account")
    if user.role == "admin" and not body.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin accounts cannot be deactivated. Only Policy Analyst and Expert Reviewer accounts can be deactivated.",
        )
    user.is_active = body.is_active
    db.commit()
    db.refresh(user)
    audit_service.log(
        db, action="user_status_changed", user_id=payload.get("sub"),
        entity_type="user", entity_id=user_id,
        metadata={"is_active": body.is_active},
    )
    return user
