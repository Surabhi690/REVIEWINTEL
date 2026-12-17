"""Every number shown in either portal is computed here from stored reviews."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AppSetting, Product, Review

LABELS = ["positive", "negative", "neutral", "mixed"]
DEFAULT_THRESHOLDS = {"limited": 5, "emerging": 20, "established": 50, "large": 100}


def thresholds(db: Session) -> dict:
    row = db.scalar(select(AppSetting).where(AppSetting.key == "thresholds"))
    return row.value if row else DEFAULT_THRESHOLDS


def evidence(count: int, t: dict) -> str:
    if count < t["limited"]:
        return "Insufficient evidence"
    if count < t["emerging"]:
        return "Limited evidence"
    if count < t["established"]:
        return "Emerging pattern"
    return "More established pattern" if count < t["large"] else "Larger review sample"


def load(db: Session, product_id: int | None = None, public: bool = True) -> list[Review]:
    query = select(Review)
    if product_id:
        query = query.where(Review.product_id == product_id)
    # Shoppers see approved reviews; admins see everything.
    if public:
        query = query.where(Review.status == "approved")
    return list(db.scalars(query).all())


def label_of(review: Review) -> str:
    return review.sentiment.label if review.sentiment else "neutral"


def summarise(reviews: list[Review]) -> dict:
    counts = Counter(label_of(r) for r in reviews)
    total = len(reviews)
    ratings = [r.rating for r in reviews if r.rating]
    return {
        "total": total,
        **{k: counts.get(k, 0) for k in LABELS},
        "percent": {k: round(100 * counts.get(k, 0) / total, 1) if total else 0 for k in LABELS},
        "ratio": round(counts["positive"] / counts["negative"], 2) if counts.get("negative") else None,
        "average_rating": round(mean(ratings), 2) if ratings else None,
        "rated": len(ratings),
        "sample": sum(r.is_synthetic for r in reviews),
        "external": sum(r.source == "external" for r in reviews),
        "latest": max((r.original_date for r in reviews if r.original_date), default=None),
    }


def rating_distribution(reviews: list[Review]) -> list[dict]:
    counts = Counter(r.rating for r in reviews if r.rating)
    return [{"rating": n, "count": counts.get(n, 0)} for n in range(1, 6)]


def aspect_table(reviews: list[Review]) -> list[dict]:
    table = defaultdict(lambda: {"positive": 0, "negative": 0, "neutral": 0, "positive_ids": [], "negative_ids": []})
    newest_first = sorted(reviews, key=lambda r: r.original_date or date.min, reverse=True)
    for review in newest_first:
        for a in review.aspects:
            row = table[a.aspect]
            row[a.polarity] += 1
            if a.polarity != "neutral":
                row[f"{a.polarity}_ids"].append(review.id)
    return sorted(
        ({"aspect": k, **v, "mentions": v["positive"] + v["negative"] + v["neutral"]} for k, v in table.items()),
        key=lambda r: -r["mentions"],
    )


def timeline(reviews: list[Review], by: str = "month") -> list[dict]:
    """Buckets by original review date. Undated reviews are left out, never guessed."""
    buckets: dict[str, Counter] = defaultdict(Counter)
    for r in reviews:
        if r.original_date:
            key = r.original_date.isoformat() if by == "day" else r.original_date.strftime("%Y-%m")
            buckets[key][label_of(r)] += 1
    return [{"period": k, **{l: v.get(l, 0) for l in LABELS}, "total": sum(v.values())}
            for k, v in sorted(buckets.items())]


def between(reviews: list[Review], start: date, end: date) -> list[Review]:
    return [r for r in reviews if r.original_date and start <= r.original_date <= end]


def recency(reviews: list[Review], today: date, start: date | None = None, end: date | None = None) -> dict:
    windows = {
        "today": today,
        "this_week": today - timedelta(days=today.weekday()),
        "this_month": today.replace(day=1),
        "last_3_months": today - timedelta(days=89),
    }
    out = {k: summarise(between(reviews, v, today)) for k, v in windows.items()}
    out["older"] = summarise([r for r in reviews if r.original_date and r.original_date < windows["last_3_months"]])
    out["undated"] = sum(1 for r in reviews if not r.original_date)

    end = end or today
    start = start or end - timedelta(days=29)
    length = (end - start).days + 1
    current = between(reviews, start, end)
    previous = between(reviews, start - timedelta(days=length), start - timedelta(days=1))
    out["range"] = {"start": start, "end": end, "days": length}
    out["current"] = summarise(current)
    out["previous"] = summarise(previous)
    out["series"] = timeline(current, "day" if length <= 92 else "month")

    # A complaint "spike" needs both a real count and a clear jump.
    now = Counter(a.aspect for r in current for a in r.aspects if a.polarity == "negative")
    before = Counter(a.aspect for r in previous for a in r.aspects if a.polarity == "negative")
    out["spikes"] = [{"aspect": a, "now": n, "before": before.get(a, 0)}
                     for a, n in now.most_common() if n >= 4 and n >= 1.5 * max(before.get(a, 0), 1)]
    return out


def product_rows(db: Session, public: bool = True) -> list[dict]:
    by_product = defaultdict(list)
    for r in load(db, public=public):
        by_product[r.product_id].append(r)
    t = thresholds(db)
    rows = []
    for p in db.scalars(select(Product)).all():
        stats = summarise(by_product[p.id])
        rows.append({**card(p), "stats": stats, "evidence": evidence(stats["total"], t)})
    return rows


def card(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "brand": p.brand.name if p.brand else "", "category": p.category,
            "price": p.price, "currency": p.currency, "image_url": p.image_url,
            "description": p.description[:160],
            "is_synthetic": p.is_synthetic, "views": p.view_count, "created_at": p.created_at}
