"""Admin APIs. The router-level dependency rejects anyone who is not an administrator."""
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..ai import llm, sentiment, text, verdict
from ..database import get_db
from ..models import (AIInsight, AppSetting, AuditLog, Brand, ModerationHistory, Notification, Product,
                      ProductSpecification, Review, ReviewReport, User)
from ..schemas import Moderate, ProductIn, Thresholds
from ..security import audit, require_admin
from ..services import analytics, discovery, reports
from .common import review_out
from .profile import ACTIVITY

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def names(db: Session) -> dict[int, str]:
    return {p.id: p.name for p in db.scalars(select(Product)).all()}


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    reviews = analytics.load(db, public=False)
    products = db.scalars(select(Product)).all()
    category = {p.id: p.category for p in products}
    by_category = sorted({category[r.product_id] for r in reviews})
    product_names = {p.id: p.name for p in products}
    latest = sorted(reviews, key=lambda r: (r.created_at, r.id), reverse=True)[:6]
    today = date.today()
    return {
        "stats": analytics.summarise(reviews),
        "products": len(products),
        "customers": db.scalar(select(func.count()).select_from(User).where(User.role == "customer")),
        "pending": sum(r.status == "pending" for r in reviews),
        "ratings": analytics.rating_distribution(reviews),
        "monthly": analytics.timeline(reviews)[-12:],
        "daily": analytics.recency(reviews, today)["series"],
        "categories": [{"category": c, **analytics.summarise([r for r in reviews if category[r.product_id] == c])}
                       for c in by_category],
        "by_product": sorted(
            ({"name": p.name, "id": p.id, **analytics.summarise([r for r in reviews if r.product_id == p.id])}
             for p in products), key=lambda x: -x["total"])[:10],
        "recent": [review_out(r, None, product_names[r.product_id]) for r in latest],
    }


@router.get("/products")
def product_table(db: Session = Depends(get_db)):
    return analytics.product_rows(db, public=False)


@router.put("/products/{product_id}")
def update_product(product_id: int, body: ProductIn, admin: User = Depends(require_admin),
                   db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found.")
    brand = None
    if body.brand.strip():
        brand = db.scalar(select(Brand).where(func.lower(Brand.name) == body.brand.strip().lower()))
        brand = brand or Brand(name=body.brand.strip())
    for field in ("name", "category", "description", "price", "currency", "image_url"):
        setattr(product, field, getattr(body, field))
    product.brand = brand
    # Unchanged specifications keep a record of where they came from.
    origins = {(s.name, s.value): s.origin for s in product.specs}
    product.specs = [ProductSpecification(name=s.name, value=s.value,
                                          origin=origins.get((s.name, s.value), "user")) for s in body.specs]
    audit(db, admin, "product.update", product.name)
    db.commit()
    return {"id": product.id}


@router.get("/attention")
def attention(db: Session = Depends(get_db)):
    """What is waiting on a moderator, and what customers have been doing."""
    statuses = dict(db.execute(select(Review.status, func.count()).group_by(Review.status)).all())
    reported = db.scalar(select(func.count(func.distinct(ReviewReport.review_id)))
                         .where(ReviewReport.resolved.is_(False)))
    high = db.scalar(select(func.count()).select_from(AIInsight).where(AIInsight.severity == "high"))
    rows = db.execute(select(AuditLog, User.name, User.avatar).join(User, User.id == AuditLog.user_id)
                      .where(User.role == "customer").order_by(AuditLog.id.desc()).limit(8)).all()
    return {
        "statuses": {s: statuses.get(s, 0) for s in ("pending", "approved", "rejected", "flagged")},
        "reported": reported, "high_insights": high,
        "synthetic": db.scalar(select(func.count()).select_from(Review).where(Review.is_synthetic)),
        "activity": [{"name": name, "avatar_url": f"/uploads/{avatar}" if avatar else "",
                      "text": ACTIVITY.get(a.action, a.action), "at": a.created_at} for a, name, avatar in rows],
    }


@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found.")
    audit(db, admin, "product.delete", product.name)
    db.delete(product)
    db.commit()


@router.get("/reviews")
def all_reviews(sentiment: str = "", status: str = "", product_id: int = 0, queue: str = "", q: str = "",
                aspect: str = "", polarity: str = "", start: date | None = None, end: date | None = None,
                page: int = 1, size: int = 15, db: Session = Depends(get_db)):
    reviews = analytics.load(db, product_id or None, public=False)
    reports_by_review: dict[int, list[str]] = {}
    for rep in db.scalars(select(ReviewReport).where(ReviewReport.resolved.is_(False))).all():
        reports_by_review.setdefault(rep.review_id, []).append(rep.reason)

    def keep(r: Review) -> bool:
        flags = r.analysis.flags if r.analysis else []
        return all([
            not sentiment or analytics.label_of(r) == sentiment,
            not status or r.status == status,
            not q or q.lower() in r.body.lower(),
            not aspect or any(a.aspect == aspect and (not polarity or a.polarity == polarity) for a in r.aspects),
            not start or (r.original_date is not None and r.original_date >= start),
            not end or (r.original_date is not None and r.original_date <= end),
            queue != "reported" or r.id in reports_by_review,
            queue != "duplicates" or any(f.startswith("Nearly identical") for f in flags),
            queue != "suspicious" or bool(flags),
        ])

    matched = sorted(filter(keep, reviews), key=lambda r: (r.original_date or date.min, r.id), reverse=True)
    size = max(1, min(size, 100))
    begin = (max(page, 1) - 1) * size
    product_names = names(db)
    pictured = {p.id: p for p in db.scalars(select(Product)).all()}
    items = []
    for r in matched[begin:begin + size]:
        item = review_out(r, None, product_names[r.product_id])
        a = r.analysis
        item["flags"] = a.flags if a else []
        item["reports"] = reports_by_review.get(r.id, [])
        item["product_image"] = pictured[r.product_id].image_url
        item["product_category"] = pictured[r.product_id].category
        items.append(item)
    return {"total": len(matched), "items": items}


@router.post("/reviews/{review_id}/moderate")
def moderate(review_id: int, body: Moderate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(404, "Review not found.")
    if body.status in ("rejected", "flagged") and len(body.reason.strip()) < 5:
        raise HTTPException(422, "Give a short reason. It is kept in the audit history.")
    db.add(ModerationHistory(review_id=review.id, admin_id=admin.id, from_status=review.status,
                             to_status=body.status, reason=body.reason.strip()))
    review.status = body.status
    for rep in db.scalars(select(ReviewReport).where(ReviewReport.review_id == review.id)).all():
        rep.resolved = True
    if review.user_id:
        name = db.get(Product, review.product_id).name
        db.add(Notification(user_id=review.user_id, message=f"Your review of {name} is now {body.status}."))
    audit(db, admin, "review.moderate", f"review {review.id} -> {body.status}")
    db.commit()
    return {"status": review.status}


@router.post("/reviews/{review_id}/verify")
def verify(review_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Mark a purchase as verified after checking proof outside the app."""
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(404, "Review not found.")
    if review.is_synthetic or review.verification != "claimed":
        raise HTTPException(409, "Only a real review that claims a purchase can be verified.")
    review.verification = "verified"
    audit(db, admin, "review.verify", f"review {review.id}")
    db.commit()
    return {"verification": "verified"}


@router.get("/reviews/{review_id}/history")
def history(review_id: int, db: Session = Depends(get_db)):
    rows = db.execute(select(ModerationHistory, User.name).join(User, User.id == ModerationHistory.admin_id)
                      .where(ModerationHistory.review_id == review_id).order_by(ModerationHistory.id.desc())).all()
    return [{"by": n, "from": h.from_status, "to": h.to_status, "reason": h.reason, "at": h.created_at}
            for h, n in rows]


@router.get("/timeline")
def review_timeline(start: date | None = None, end: date | None = None, product_id: int = 0,
                    db: Session = Depends(get_db)):
    if start and end and start > end:
        raise HTTPException(422, "The start date is after the end date.")
    reviews = analytics.load(db, product_id or None, public=False)
    data = analytics.recency(reviews, date.today(), start, end)
    window = analytics.between(reviews, data["range"]["start"], data["range"]["end"])
    window.sort(key=lambda r: (r.original_date, r.id), reverse=True)
    product_names = names(db)
    pick = lambda label: [review_out(r, None, product_names[r.product_id])
                          for r in window if analytics.label_of(r) == label][:4]
    return {**data, "recent_negative": pick("negative"), "recent_positive": pick("positive")}


@router.get("/aspects")
def aspect_heatmap(db: Session = Depends(get_db)):
    reviews = analytics.load(db, public=False)
    rows = []
    for pid, name in names(db).items():
        table = analytics.aspect_table([r for r in reviews if r.product_id == pid])
        rows.append({"id": pid, "name": name,
                     "cells": {a["aspect"]: {"positive": a["positive"], "negative": a["negative"]} for a in table}})
    overall = analytics.aspect_table(reviews)
    complaints = [s for r in reviews if r.analysis for s in r.analysis.statements.get("negative", [])]
    return {"aspects": [a["aspect"] for a in overall], "rows": rows,
            "overall": [{k: a[k] for k in ("aspect", "positive", "negative", "neutral")} for a in overall],
            "topics": text.topics(complaints, 5)}


def insight_out(i: AIInsight, product_names: dict, db: Session) -> dict:
    examples = db.scalars(select(Review).where(Review.id.in_(i.example_ids))).all()
    return {"id": i.id, "product_id": i.product_id, "product": product_names.get(i.product_id), "title": i.title,
            "explanation": i.explanation, "metrics": i.metrics, "review_count": i.review_count,
            "period": i.period, "severity": i.severity, "action": i.action, "generated_at": i.created_at,
            "examples": [{"id": r.id, "body": r.body, "date": r.original_date} for r in examples]}


def regenerate(db: Session) -> int:
    reviews = analytics.load(db, public=False)
    reviews = [r for r in reviews if r.status != "rejected"]
    db.execute(delete(AIInsight))
    count = 0
    for product in db.scalars(select(Product)).all():
        for item in verdict.insights_for(product, [r for r in reviews if r.product_id == product.id]):
            db.add(AIInsight(**item))
            count += 1
    db.commit()
    return count


@router.get("/insights")
def insights(db: Session = Depends(get_db)):
    order = {"high": 0, "medium": 1, "low": 2}
    rows = sorted(db.scalars(select(AIInsight)).all(), key=lambda i: (order[i.severity], -i.review_count))
    product_names = names(db)
    return [insight_out(i, product_names, db) for i in rows]


@router.post("/insights/generate")
def generate(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    audit(db, admin, "insights.generate")
    return {"count": regenerate(db)}


@router.put("/thresholds")
def set_thresholds(body: Thresholds, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.scalar(select(AppSetting).where(AppSetting.key == "thresholds"))
    if row:
        row.value = body.model_dump()
    else:
        db.add(AppSetting(key="thresholds", value=body.model_dump()))
    audit(db, admin, "settings.thresholds", str(body.model_dump()))
    db.commit()
    return body


@router.get("/audit")
def audit_log(db: Session = Depends(get_db)):
    rows = db.execute(select(AuditLog, User.name).outerjoin(User, User.id == AuditLog.user_id)
                      .order_by(AuditLog.id.desc()).limit(60)).all()
    return [{"by": n or "Deleted user", "action": a.action, "detail": a.detail, "at": a.created_at} for a, n in rows]


@router.post("/import")
async def import_dataset(file: UploadFile = File(...), admin: User = Depends(require_admin),
                         db: Session = Depends(get_db)):
    data = await file.read(5_000_001)
    if len(data) > 5_000_000:
        raise HTTPException(413, "Files must be under 5 MB.")
    try:
        result = discovery.import_file(db, data, file.filename or "dataset.csv")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    audit(db, admin, "dataset.import", f"{file.filename}: {result['added']} added")
    db.commit()
    return result


@router.get("/export/{kind}.{fmt}")
def export(kind: str, fmt: str, product_id: int = 0, db: Session = Depends(get_db)):
    if kind not in reports.TITLES or fmt not in ("csv", "pdf"):
        raise HTTPException(404, "Unknown report.")
    head, rows = reports.rows_for(db, kind, product_id or None)
    body = reports.to_csv(head, rows) if fmt == "csv" else reports.to_pdf(reports.TITLES[kind], head, rows)
    media = "text/csv" if fmt == "csv" else "application/pdf"
    return Response(body, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="reviewintel-{kind}.{fmt}"'})


@router.get("/ai-status")
def ai_status(admin: User = Depends(require_admin)):
    """Which sentiment backend is scoring reviews and whether the language model is reachable. No secrets."""
    return {"sentiment": sentiment.status(), "llm": llm.status()}
