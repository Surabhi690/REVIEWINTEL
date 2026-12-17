"""Browsing, writing, editing, reporting and marking reviews helpful."""
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..ai.text import fingerprint
from ..database import get_db
from ..models import (HelpfulVote, ModerationHistory, Product, Review, ReviewImage, ReviewReport,
                      ReviewSentiment, User)
from ..schemas import ReportIn, ReviewIn
from ..security import audit, current_user, optional_user
from ..services.analysis import analyse
from ..services.images import save_image
from .common import review_out
from .products import get_product

router = APIRouter(prefix="/api", tags=["reviews"])


@router.get("/products/{product_id}/reviews")
def explore(product_id: int, sentiment: str = "", rating: int = 0, verified: bool = False, source: str = "",
            aspect: str = "", sort: str = "recent", page: int = 1, size: int = 10, ids: str = "",
            user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    get_product(db, product_id)
    # Everyone sees approved reviews; a signed-in author also sees their own.
    visible = Review.status == "approved"
    if user:
        visible = or_(visible, Review.user_id == user.id)
    query = select(Review).outerjoin(ReviewSentiment).where(Review.product_id == product_id, visible)
    if sentiment:
        query = query.where(ReviewSentiment.label == sentiment)
    if rating:
        query = query.where(Review.rating == rating)
    if verified:
        query = query.where(Review.verification == "verified")
    if source:
        query = query.where(Review.source == source)
    if ids:
        query = query.where(Review.id.in_([int(i) for i in ids.split(",") if i.isdigit()]))
    reviews = list(db.scalars(query).all())
    if aspect:
        reviews = [r for r in reviews if any(a.aspect == aspect for a in r.aspects)]
    if sort == "helpful":
        reviews.sort(key=lambda r: (-r.helpful_count, -r.id))
    else:
        # Undated reviews go last in either direction.
        dated = sorted((r for r in reviews if r.original_date),
                       key=lambda r: (r.original_date, r.id), reverse=sort != "oldest")
        reviews = dated + [r for r in reviews if not r.original_date]
    size = max(1, min(size, 50))
    start = (max(page, 1) - 1) * size
    return {"total": len(reviews), "items": [review_out(r, user) for r in reviews[start:start + size]]}


def apply(review: Review, body: ReviewIn) -> None:
    for field in ("rating", "body", "pros", "cons", "quality_rating", "value_rating",
                  "packaging_rating", "performance_rating"):
        setattr(review, field, getattr(body, field))
    review.body = review.body.strip()
    review.fingerprint = fingerprint(review.body)
    if body.experienced_on and body.experienced_on > date.today():
        raise HTTPException(422, "The date cannot be in the future.")
    if review.verification != "verified":
        review.verification = "claimed" if body.purchased else "unverified"


@router.post("/products/{product_id}/reviews", status_code=201)
def submit(product_id: int, body: ReviewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    product = get_product(db, product_id)
    if db.scalar(select(Review.id).where(Review.product_id == product_id, Review.user_id == user.id)):
        raise HTTPException(409, "You have already reviewed this product. Edit that review instead.")
    review = Review(product_id=product_id, user_id=user.id, author_name=user.name, status="pending",
                    original_date=body.experienced_on or date.today(), verification="unverified")
    apply(review, body)
    db.add(review)
    db.flush()
    analyse(db, review, product)
    audit(db, user, "review.create", f"review {review.id}")
    db.commit()
    return review_out(review, user, product.name)


def own_review(db: Session, review_id: int, user: User) -> Review:
    review = db.get(Review, review_id)
    if not review or review.user_id != user.id:
        raise HTTPException(404, "That review is not one of yours.")
    return review


@router.put("/reviews/{review_id}")
def edit(review_id: int, body: ReviewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    review = own_review(db, review_id, user)
    product = db.get(Product, review.product_id)
    apply(review, body)
    if body.experienced_on:
        review.original_date = body.experienced_on
    review.status = "pending"  # edited text goes back to moderation
    analyse(db, review, product)
    audit(db, user, "review.edit", f"review {review.id}")
    db.commit()
    return review_out(review, user, product.name)


@router.delete("/reviews/{review_id}", status_code=204)
def remove(review_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own_review(db, review_id, user))
    audit(db, user, "review.delete", f"review {review_id}")
    db.commit()


@router.post("/reviews/{review_id}/images", status_code=201)
async def add_image(review_id: int, file: UploadFile = File(...), user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    review = own_review(db, review_id, user)
    if len(review.images) >= 3:
        raise HTTPException(409, "A review can have up to three photos.")
    name = await save_image(file, 3)
    review.images.append(ReviewImage(filename=name))
    review.status = "pending"
    db.commit()
    return {"url": f"/uploads/{name}"}


@router.post("/reviews/{review_id}/helpful")
def helpful(review_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    review = db.get(Review, review_id)
    if not review or review.status != "approved":
        raise HTTPException(404, "Review not found.")
    if review.user_id == user.id:
        raise HTTPException(409, "You cannot mark your own review as helpful.")
    vote = db.scalar(select(HelpfulVote).where(HelpfulVote.review_id == review_id, HelpfulVote.user_id == user.id))
    if not vote:
        db.add(HelpfulVote(review_id=review_id, user_id=user.id))
        review.helpful_count += 1
        db.commit()
    return {"helpful": review.helpful_count}


@router.post("/reviews/{review_id}/report", status_code=201)
def report(review_id: int, body: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(Review, review_id):
        raise HTTPException(404, "Review not found.")
    if db.scalar(select(ReviewReport.id).where(ReviewReport.review_id == review_id, ReviewReport.user_id == user.id)):
        raise HTTPException(409, "You have already reported this review.")
    db.add(ReviewReport(review_id=review_id, user_id=user.id, reason=body.reason))
    audit(db, user, "review.report", f"review {review_id}")
    db.commit()
    return {"message": "Thanks. A moderator will look at it."}


def with_owner_details(db: Session, review: Review, user: User) -> dict:
    """What the author sees: the product, and why a review was turned down."""
    product = db.get(Product, review.product_id)
    out = review_out(review, user, product.name)
    out["product"] = {"id": product.id, "name": product.name, "category": product.category,
                      "image_url": product.image_url}
    out["moderator_note"] = ""
    if review.status == "rejected":
        out["moderator_note"] = db.scalar(select(ModerationHistory.reason).where(
            ModerationHistory.review_id == review.id, ModerationHistory.to_status == "rejected")
            .order_by(ModerationHistory.id.desc()).limit(1)) or ""
    return out


@router.get("/me/reviews")
def mine(user: User = Depends(current_user), db: Session = Depends(get_db)):
    reviews = db.scalars(select(Review).where(Review.user_id == user.id).order_by(Review.id.desc())).all()
    return [with_owner_details(db, r, user) for r in reviews]


@router.get("/products/{product_id}/my-review")
def my_review(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    review = db.scalar(select(Review).where(Review.product_id == product_id, Review.user_id == user.id))
    return with_owner_details(db, review, user) if review else None
