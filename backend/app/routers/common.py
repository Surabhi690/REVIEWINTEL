"""Shared serialisation."""
from ..models import Review, User


def review_out(r: Review, viewer: User | None = None, product_name: str | None = None) -> dict:
    mine = bool(viewer and r.user_id == viewer.id)
    admin = bool(viewer and viewer.role == "admin")
    s, a = r.sentiment, r.analysis
    out = {
        "id": r.id, "product_id": r.product_id, "product_name": product_name,
        "author": r.author_name, "rating": r.rating, "body": r.body, "pros": r.pros, "cons": r.cons,
        "date": r.original_date, "received_at": r.created_at, "source": r.source, "source_name": r.source_name,
        "source_url": r.external.source_url if r.external else "",
        "verification": r.verification, "status": r.status, "helpful": r.helpful_count,
        "is_synthetic": r.is_synthetic, "analysis_status": r.analysis_status, "mine": mine,
        "sentiment": {"label": s.label, "score": s.score, "confidence": s.confidence, "model": s.model} if s else None,
        "aspects": [{"aspect": x.aspect, "polarity": x.polarity, "snippet": x.snippet} for x in r.aspects],
        "images": [f"/uploads/{i.filename}" for i in r.images],
        "ratings": {"quality": r.quality_rating, "value": r.value_rating,
                    "packaging": r.packaging_rating, "performance": r.performance_rating},
    }
    # Flags are for the author and moderators, not for other shoppers.
    if (mine or admin) and a:
        out["analysis"] = {"key_phrases": a.key_phrases, "statements": a.statements,
                           "quality": a.quality, "flags": a.flags, "mentions": a.mentions}
    return out
