"""Runs one review through the whole pipeline and stores the result."""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..ai import aspects, sentiment, text
from ..models import (Product, Review, ReviewAnalysis, ReviewAspect, ReviewSentiment, utcnow)

EMPTY = {"", "none", "nothing", "no", "na", "n/a", "nil"}


def analyse(db: Session, review: Review, product: Product, check_similar: bool = True) -> Review:
    result = sentiment.classify(review.body)
    found = aspects.extract(result["scored"], product.category)

    # What the reviewer typed under "liked" and "disliked" already carries its polarity.
    seen = {(a["aspect"], a["polarity"]) for a in found}
    for field, kind, score in (("pros", "positive", 1.0), ("cons", "negative", -1.0)):
        value = (getattr(review, field) or "").strip()
        if value.lower() not in EMPTY:
            for item in aspects.extract([(value, score)], product.category):
                if (item["aspect"], kind) not in seen:
                    found.append(item)

    similar_id, similarity, recent = None, 0.0, 0
    if check_similar:
        others = db.execute(
            select(Review.id, Review.body).where(Review.product_id == product.id, Review.id != (review.id or 0))
            .order_by(Review.id.desc()).limit(300)
        ).all()
        similar_id, similarity = text.nearest(review.body, [tuple(r) for r in others])
        if review.user_id:
            recent = db.scalar(select(func.count()).select_from(Review).where(
                Review.user_id == review.user_id, Review.created_at >= utcnow() - timedelta(days=1)))

    check = text.quality(review.body, review.rating, result["label"], len({a["aspect"] for a in found}))
    specs = [(s.name, s.value) for s in product.specs]

    # Delete old rows first so re-analysis after an edit does not collide.
    review.sentiment = None
    review.analysis = None
    review.aspects = []
    db.flush()
    review.sentiment = ReviewSentiment(
        label=result["label"], score=result["score"], confidence=result["confidence"], model=result["model"])
    review.aspects = [ReviewAspect(**a) for a in found]
    review.analysis = ReviewAnalysis(
        key_phrases=text.key_phrases(review.body),
        statements=result["statements"],
        quality=check,
        flags=text.suspicious_flags(review.body, check, similar_id, similarity, recent),
        mentions=aspects.spec_mentions(review.body, specs),
    )
    review.analysis_status = "done"
    return review
