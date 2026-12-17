"""The signed-in person's own account. Nothing here takes a user id from the client."""
from collections import Counter

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (AuditLog, ModerationHistory, Notification, Product, ProductView, Review,
                      SavedProduct, User, utcnow)
from ..schemas import PasswordIn, ProfileIn
from ..security import (audit, create_token, current_user, hash_password, optional_user, throttle,
                        verify_password)
from ..services import analytics
from ..services.images import delete_image, save_image
from .auth import public_user

router = APIRouter(prefix="/api", tags=["profile"])

ACTIVITY = {
    "register": "Created your account", "login": "Signed in", "review.create": "Wrote a review",
    "review.edit": "Edited a review", "review.delete": "Deleted a review", "review.report": "Reported a review",
    "product.create": "Added a product", "reviews.discover": "Looked for external reviews",
    "profile.update": "Updated your name", "profile.photo": "Changed your profile picture",
    "profile.password": "Changed your password", "review.moderate": "Moderated a review",
    "review.verify": "Verified a purchase", "product.update": "Edited a product",
    "product.delete": "Deleted a product", "dataset.import": "Imported a dataset",
    "insights.generate": "Regenerated insights", "settings.thresholds": "Changed evidence thresholds",
}


def commit_once(db: Session) -> None:
    """Two tabs can add the same saved or viewed row at once; the second one has nothing to do."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


def cards(db: Session, product_ids: list[int]) -> list[dict]:
    rows = {r["id"]: r for r in analytics.product_rows(db)}
    return [rows[i] for i in product_ids if i in rows]


@router.get("/profile")
def profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    statuses = Counter(db.scalars(select(Review.status).where(Review.user_id == user.id)).all())
    saved = db.scalars(select(SavedProduct.product_id).where(SavedProduct.user_id == user.id)
                       .order_by(SavedProduct.id.desc())).all()
    recent = db.scalars(select(ProductView.product_id).where(ProductView.user_id == user.id)
                        .order_by(ProductView.viewed_at.desc()).limit(8)).all()
    activity = db.scalars(select(AuditLog).where(AuditLog.user_id == user.id)
                          .order_by(AuditLog.id.desc()).limit(20)).all()
    return {
        "user": public_user(user),
        "reviews": {"total": sum(statuses.values()),
                    **{s: statuses.get(s, 0) for s in ("approved", "pending", "rejected", "flagged")}},
        "moderated": db.scalar(select(func.count()).select_from(ModerationHistory)
                               .where(ModerationHistory.admin_id == user.id)),
        "saved": cards(db, saved),
        "recent": cards(db, recent),
        "activity": [{"text": ACTIVITY.get(a.action, a.action), "at": a.created_at} for a in activity],
    }


@router.put("/profile")
def update(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    # Only the name. Role and email are not accepted from the client.
    user.name = body.name
    for review in db.scalars(select(Review).where(Review.user_id == user.id)).all():
        review.author_name = body.name
    audit(db, user, "profile.update")
    db.commit()
    return public_user(user)


@router.post("/profile/avatar")
async def set_avatar(file: UploadFile = File(...), user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    name = await save_image(file, 2)
    old, user.avatar = user.avatar, name
    audit(db, user, "profile.photo")
    db.commit()
    delete_image(old)
    return public_user(user)


@router.delete("/profile/avatar")
def remove_avatar(user: User = Depends(current_user), db: Session = Depends(get_db)):
    old, user.avatar = user.avatar, ""
    audit(db, user, "profile.photo")
    db.commit()
    delete_image(old)
    return public_user(user)


@router.put("/profile/password")
def change_password(body: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    throttle(f"password:{user.id}")
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(422, "Your current password is not correct.")
    if body.new_password == body.current_password:
        raise HTTPException(422, "Choose a password different from the current one.")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    audit(db, user, "profile.password")
    db.commit()
    return {"token": create_token(user)}


@router.post("/profile/notifications/read", status_code=204)
def read_notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    for note in db.scalars(select(Notification).where(Notification.user_id == user.id,
                                                      Notification.read.is_(False))).all():
        note.read = True
    db.commit()


def existing_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "That product does not exist.")
    return product


@router.put("/products/{product_id}/save")
def save(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    existing_product(db, product_id)
    if not db.scalar(select(SavedProduct.id).where(SavedProduct.user_id == user.id,
                                                   SavedProduct.product_id == product_id)):
        db.add(SavedProduct(user_id=user.id, product_id=product_id))
        commit_once(db)
    return {"saved": True}


@router.delete("/products/{product_id}/save")
def unsave(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(SavedProduct).where(SavedProduct.user_id == user.id,
                                               SavedProduct.product_id == product_id))
    if row:
        db.delete(row)
        db.commit()
    return {"saved": False}


@router.post("/products/{product_id}/viewed", status_code=204)
def viewed(product_id: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    """Called by the product page itself, so dashboards reading a product do not count as visits."""
    existing_product(db, product_id).view_count += 1
    if user:
        row = db.scalar(select(ProductView).where(ProductView.user_id == user.id,
                                                  ProductView.product_id == product_id))
        if row:
            row.viewed_at = utcnow()
        else:
            db.add(ProductView(user_id=user.id, product_id=product_id))
    commit_once(db)
