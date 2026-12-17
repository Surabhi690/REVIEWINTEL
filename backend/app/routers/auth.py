from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Notification, User, UserPreference
from ..schemas import CATEGORIES, Login, Preferences, Register
from ..security import (audit, clear_throttle, create_token, current_user, hash_password, throttle,
                        verify_password)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def session_for(user: User) -> dict:
    return {"token": create_token(user), "user": {"id": user.id, "name": user.name,
                                                  "email": user.email, "role": user.role}}


@router.post("/register", status_code=201)
def register(body: Register, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(409, "An account with this email already exists.")
    # Self-registration only ever creates customers.
    user = User(email=email, name=body.name.strip(), password_hash=hash_password(body.password), role="customer")
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id))
    audit(db, user, "register")
    db.commit()
    return session_for(user)


@router.post("/login")
def login(body: Login, request: Request, db: Session = Depends(get_db)):
    key = f"{request.client.host if request.client else '?'}:{body.email.lower()}"
    throttle(key)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect.")
    clear_throttle(key)
    audit(db, user, "login")
    db.commit()
    return session_for(user)


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    notes = db.scalars(select(Notification).where(Notification.user_id == user.id)
                       .order_by(Notification.id.desc()).limit(10)).all()
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role,
            "categories": prefs.categories if prefs else [],
            "notifications": [{"id": n.id, "message": n.message, "read": n.read} for n in notes]}


@router.put("/preferences")
def preferences(body: Preferences, user: User = Depends(current_user), db: Session = Depends(get_db)):
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    if not prefs:
        prefs = UserPreference(user_id=user.id)
        db.add(prefs)
    prefs.categories = [c for c in body.categories if c in CATEGORIES]
    db.commit()
    return {"categories": prefs.categories}
