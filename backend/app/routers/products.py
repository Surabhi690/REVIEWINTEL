"""Public catalogue, product intelligence, comparison and adding products."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..ai import llm, text, verdict
from ..database import get_db
from ..models import Brand, Product, ProductComparison, ProductSource, ProductSpecification, Review, User
from ..schemas import CATEGORIES, ProductIn, Question, UrlIn
from ..security import audit, current_user, optional_user, throttle
from ..services import analytics, discovery, extraction

router = APIRouter(prefix="/api", tags=["products"])


def get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "That product does not exist.")
    return product


@router.get("/meta")
def meta(db: Session = Depends(get_db)):
    return {"categories": CATEGORIES, "thresholds": analytics.thresholds(db), "llm": llm.enabled()}


@router.get("/home")
def home(db: Session = Depends(get_db)):
    rows = analytics.product_rows(db)
    month_ago = date.today() - timedelta(days=30)
    recent = dict(db.execute(select(Review.product_id, func.count()).where(
        Review.status == "approved", Review.original_date >= month_ago).group_by(Review.product_id)).all())
    top = lambda key: sorted(rows, key=key, reverse=True)[:4]
    well_reviewed = [r for r in rows if r["evidence"] != "Insufficient evidence"]
    approved = analytics.load(db)
    by_id = {r["id"]: r for r in rows}
    latest: dict[int, Review] = {}
    for review in sorted((r for r in approved if r.original_date), key=lambda r: (r.original_date, r.id), reverse=True):
        latest.setdefault(review.product_id, review)
    highlights = []
    for kind in ("positive", "negative"):
        points = []
        for row in rows:
            table = analytics.aspect_table([r for r in approved if r.product_id == row["id"]])
            if table and row["evidence"] != "Insufficient evidence":
                best = max(table, key=lambda a: a[kind])
                if best[kind] >= 3:
                    points.append({"kind": kind, "aspect": best["aspect"], "count": best[kind],
                                   "total": row["stats"]["total"], "id": row["id"], "name": row["name"]})
        highlights += sorted(points, key=lambda p: -p["count"] / p["total"])[:3]
    return {
        "highlights": highlights,
        "recently_reviewed": [{**by_id[pid], "last_review": {"body": r.body, "date": r.original_date,
                                                             "is_synthetic": r.is_synthetic}}
                              for pid, r in list(latest.items())[:4]],
        "categories": [{"name": c, "count": sum(r["category"] == c for r in rows)} for c in CATEGORIES],
        "trending": [{**r, "recent": recent.get(r["id"], 0)} for r in top(lambda r: (recent.get(r["id"], 0), r["views"]))],
        "newest": top(lambda r: r["created_at"]),
        "most_reviewed": top(lambda r: r["stats"]["total"]),
        "loved": sorted(well_reviewed, key=lambda r: -r["stats"]["percent"]["positive"])[:4],
        "totals": {"products": len(rows), "reviews": sum(r["stats"]["total"] for r in rows),
                   "sample": sum(r["stats"]["sample"] for r in rows)},
    }


@router.get("/products")
def search(q: str = Query("", max_length=100), category: str = "", db: Session = Depends(get_db)):
    rows = analytics.product_rows(db)
    if category:
        rows = [r for r in rows if r["category"] == category]
    if q.strip():
        products = {p.id: p for p in db.scalars(select(Product)).all()}
        words = q.lower().split()

        def haystack(r):
            p = products[r["id"]]
            specs = " ".join(f"{s.name} {s.value}" for s in p.specs)
            return f"{p.name} {r['brand']} {p.category} {p.description} {specs}".lower()

        rows = [r for r in rows if all(w in haystack(r) for w in words)]
    return sorted(rows, key=lambda r: -r["stats"]["total"])


@router.post("/products/preview")
def preview(body: UrlIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    throttle(f"preview:{user.id}", limit=20)
    try:
        result = extraction.preview(body.url)
    except extraction.ExtractionError as exc:
        raise HTTPException(422, str(exc))
    existing = db.scalar(select(ProductSource.product_id).where(ProductSource.url == result["url"]))
    return {**result, "existing_id": existing}


@router.post("/products", status_code=201)
def create(body: ProductIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.url:
        existing = db.scalar(select(ProductSource.product_id).where(ProductSource.url == body.url))
        if existing:
            return {"id": existing, "existing": True}
    brand = None
    if body.brand.strip():
        brand = db.scalar(select(Brand).where(func.lower(Brand.name) == body.brand.strip().lower()))
        brand = brand or Brand(name=body.brand.strip())
    product = Product(name=body.name.strip(), brand=brand, category=body.category, description=body.description,
                      price=body.price, currency=body.currency, image_url=body.image_url, variants=body.variants)
    origin = "page" if body.method == "page-metadata" else "user"
    product.specs = [ProductSpecification(name=s.name, value=s.value, origin=origin) for s in body.specs]
    if body.url:
        product.sources = [ProductSource(url=body.url, method=body.method,
                                         domain=extraction.urlparse(body.url).hostname or "")]
    db.add(product)
    db.flush()
    audit(db, user, "product.create", product.name)
    db.commit()
    return {"id": product.id, "existing": False}


@router.get("/products/{product_id}")
def detail(product_id: int, db: Session = Depends(get_db)):
    p = get_product(db, product_id)
    reviews = analytics.load(db, p.id)
    limits = analytics.thresholds(db)
    stats = analytics.summarise(reviews)
    negative_points = [s for r in reviews if r.analysis for s in r.analysis.statements.get("negative", [])]
    today = date.today()
    ordered = sorted(reviews, key=lambda r: r.original_date or date.min, reverse=True)
    brief = lambda label: [{"id": r.id, "body": r.body, "date": r.original_date, "rating": r.rating,
                            "author": r.author_name, "is_synthetic": r.is_synthetic, "source": r.source_name}
                           for r in ordered if analytics.label_of(r) == label][:5]
    return {
        **analytics.card(p),
        "description": p.description, "variants": p.variants,
        "specs": [{"name": s.name, "value": s.value, "origin": s.origin} for s in p.specs],
        "sources": [{"url": s.url, "domain": s.domain, "method": s.method} for s in p.sources],
        "stats": stats,
        "evidence": analytics.evidence(stats["total"], limits),
        "ratings": analytics.rating_distribution(reviews),
        "aspects": analytics.aspect_table(reviews),
        "timeline": analytics.timeline(reviews)[-12:],
        "undated": sum(1 for r in reviews if not r.original_date),
        "ticks": [analytics.label_of(r) for r in reversed(ordered)],
        "recent_positive": brief("positive"),
        "recent_negative": brief("negative"),
        "complaint_topics": text.topics(negative_points),
        "verdict": verdict.product_verdict(p, reviews, limits, today),
    }


@router.post("/products/{product_id}/ask")
def ask(product_id: int, body: Question, db: Session = Depends(get_db)):
    get_product(db, product_id)
    return verdict.answer(body.question, analytics.load(db, product_id))


@router.post("/products/{product_id}/discover")
def discover(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    throttle(f"discover:{user.id}", limit=10)
    result = discovery.discover(db, get_product(db, product_id))
    audit(db, user, "reviews.discover", f"product {product_id}: {result['added']}")
    db.commit()
    return result


@router.get("/compare")
def compare(ids: str, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    try:
        wanted = list(dict.fromkeys(int(i) for i in ids.split(",")))
    except ValueError:
        raise HTTPException(422, "Product ids must be numbers.")
    if not 2 <= len(wanted) <= 4:
        raise HTTPException(422, "Pick between two and four different products.")
    limits = analytics.thresholds(db)
    items = []
    for product_id in wanted:
        p = get_product(db, product_id)
        reviews = analytics.load(db, p.id)
        v = verdict.product_verdict(p, reviews, limits, use_llm=False)
        average = lambda field: (round(sum(vals) / len(vals), 1), len(vals)) if (
            vals := [getattr(r, field) for r in reviews if getattr(r, field)]) else None
        items.append({
            **analytics.card(p), "stats": analytics.summarise(reviews), "evidence": v["evidence"],
            "specs": [{"name": s.name, "value": s.value} for s in p.specs], "variants": p.variants,
            "quality": average("quality_rating"), "value": average("value_rating"),
            "loved": v["loved"], "disliked": v["disliked"], "timeline": analytics.timeline(reviews)[-6:],
        })
    summary = verdict.compare_summary(items)
    db.add(ProductComparison(user_id=user.id if user else None, product_ids=wanted, summary=summary))
    db.commit()
    return {"items": items, "summary": summary}
