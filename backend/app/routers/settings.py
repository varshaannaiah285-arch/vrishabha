import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserSetting
from app.schemas import (
    AdminUserUpdateRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    UserOut,
    UserSettingOut,
    UserSettingUpdate,
)
from app.services.auth import get_current_user, hash_password, require_admin, verify_password

router = APIRouter(tags=["Settings & Admin"])
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _get_or_create_settings(db: Session, user: User) -> UserSetting:
    settings = db.query(UserSetting).filter(UserSetting.user_id == user.id).first()
    if not settings:
        settings = UserSetting(
            user_id=user.id,
            updated_at=datetime.now(timezone.utc),
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("/api/settings", response_model=UserSettingOut)
def get_user_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return UserSettingOut.model_validate(_get_or_create_settings(db, current_user))


@router.put("/api/settings", response_model=UserSettingOut)
def update_user_settings(
    payload: UserSettingUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = _get_or_create_settings(db, current_user)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(settings, field, val)
    settings.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(settings)
    return UserSettingOut.model_validate(settings)


@router.put("/api/settings/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    conflict = db.query(User).filter(User.email == email, User.id != current_user.id).first()
    if conflict:
        raise HTTPException(status_code=409, detail="Email is already registered to another user.")

    current_user.full_name = payload.full_name.strip()
    current_user.email = email
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/api/settings/password")
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=422, detail="New password and confirm password do not match.")
    if not any(c.isalpha() for c in payload.new_password) or not any(c.isdigit() for c in payload.new_password):
        raise HTTPException(status_code=422, detail="New password must include letters and numbers.")

    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"status": "updated", "message": "Password updated successfully."}


@router.get("/api/admin/users", response_model=list[UserOut])
def admin_list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id.asc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.patch("/api/admin/users/{user_id}", response_model=UserOut)
def admin_update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail=f"User {user_id} was not found.")
    if target.id == admin_user.id and (payload.role is not None and payload.role != "Administrator"):
        raise HTTPException(status_code=400, detail="Administrator cannot demote their own active account.")
    if target.id == admin_user.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Administrator cannot deactivate their own active account.")

    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    db.commit()
    db.refresh(target)
    return UserOut.model_validate(target)
