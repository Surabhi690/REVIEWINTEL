"""External review discovery and dataset import. Source and retrieval date are always kept."""
import io
from datetime import date

import httpx
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai.text import fingerprint
from ..models import ExternalReview, Product, Review
from . import extraction
from .analysis import analyse


def add_external(db: Session, product: Product, *, body: str, author: str, rating: int | None,
                 when: date | None, source_name: str, source_url: str = "", synthetic: bool = False,
                 verification: str = "unverified") -> bool:
    """Store one external review unless the same text already exists for this product."""
    mark = fingerprint(body)
    if db.scalar(select(Review.id).where(Review.product_id == product.id, Review.fingerprint == mark)):
        return False
    review = Review(product_id=product.id, source="external", source_name=source_name[:120],
                    author_name=author[:120], rating=rating, body=body, original_date=when,
                    status="pending", is_synthetic=synthetic, fingerprint=mark,
                    verification="unverified" if synthetic else verification)
    review.external = ExternalReview(source_url=source_url)
    db.add(review)
    analyse(db, review, product, check_similar=False)
    db.flush()
    return True


def discover(db: Session, product: Product) -> dict:
    urls = [s.url for s in product.sources if s.url]
    allowed = [u for u in urls if extraction.source_allowed(u)]
    if not allowed:
        return {"added": 0, "message": "No permitted review source is configured for this product. "
                "Reviews written on REVIEWINTEL and imported datasets still count."}
    added, problems = 0, []
    for url in allowed:
        try:
            for item in extraction.published_reviews(url):
                added += add_external(db, product, body=item["body"], author=item["author"],
                                      rating=item["rating"], when=item["date"],
                                      source_name=extraction.urlparse(url).hostname, source_url=url)
        except (extraction.ExtractionError, httpx.HTTPError) as exc:
            problems.append(str(exc))
    message = f"Found {added} new reviews. They are waiting for moderation." if added else (
        problems[0] if problems else "No new reviews were found.")
    return {"added": added, "message": message}


def import_file(db: Session, data: bytes, filename: str) -> dict:
    """CSV or Excel. Needs `body` plus `product_id`, or an exact product `name` and `brand`."""
    try:
        frame = pd.read_excel(io.BytesIO(data)) if filename.lower().endswith(".xlsx") else pd.read_csv(io.BytesIO(data))
    except Exception:  # pandas raises many types for a bad file
        raise ValueError("That file could not be read as CSV or Excel.")
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    if "body" not in frame.columns:
        raise ValueError("The file needs a 'body' column with the review text.")
    if len(frame) > 5000:
        raise ValueError("Import at most 5,000 rows at a time.")

    products = db.scalars(select(Product)).all()
    by_id = {p.id: p for p in products}
    # Exact name and brand only: similar names are often different products.
    by_name = {(p.name.strip().lower(), (p.brand.name if p.brand else "").strip().lower()): p for p in products}
    added = duplicates = 0
    skipped: list[str] = []

    for number, row in enumerate(frame.to_dict("records"), start=2):
        get = lambda k: "" if pd.isna(row.get(k, "")) else str(row.get(k, "")).strip()
        try:
            product = by_id.get(int(float(get("product_id")))) if get("product_id") else by_name.get(
                (get("name").lower(), get("brand").lower()))
            rating = int(float(get("rating"))) if get("rating") else None
            when = pd.to_datetime(get("date"), format="mixed").date() if get("date") else None
        except (ValueError, OverflowError):
            skipped.append(f"Row {number}: a number or date could not be read")
            continue
        if not product:
            skipped.append(f"Row {number}: no product with that id, or that exact name and brand")
        elif len(get("body")) < 15:
            skipped.append(f"Row {number}: review text is too short")
        elif rating is not None and not 1 <= rating <= 5:
            skipped.append(f"Row {number}: rating must be 1 to 5")
        elif add_external(db, product, body=get("body")[:5000], author=get("author") or "Anonymous",
                          rating=rating, when=when, source_name=get("source") or filename,
                          source_url=get("source_url") if get("source_url").startswith("http") else "",
                          synthetic=get("is_synthetic").lower() in ("1", "true", "yes", "1.0")):
            added += 1
        else:
            duplicates += 1
    return {"added": added, "duplicates": duplicates, "skipped": len(skipped), "problems": skipped[:10]}
