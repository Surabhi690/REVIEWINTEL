"""Four-way sentiment: positive, negative, neutral, mixed.

A review is split into clauses first ("lovely texture but the pump leaked" is two
opinions). If clear praise and a clear complaint both appear, the review is mixed
instead of being averaged into something it isn't.
"""
import re
from functools import lru_cache

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from ..config import get_settings

# Words VADER misses or under-rates in product reviews.
PRODUCT_LEXICON = {
    "leak": -2.0, "leaked": -2.2, "leaking": -2.2, "broke": -2.4, "broken": -2.2, "cracked": -2.0,
    "flimsy": -2.0, "sticky": -1.3, "greasy": -1.4, "breakout": -2.0, "breakouts": -2.0, "itchy": -1.8,
    "faded": -1.8, "shrunk": -1.9, "shrank": -1.9, "stale": -2.0, "soggy": -1.8, "overpriced": -2.1,
    "pricey": -1.3, "expensive": -1.3, "delayed": -1.8, "late": -1.2, "damaged": -2.2, "dented": -1.8,
    "lag": -1.6, "laggy": -2.0, "overheats": -2.2, "drains": -1.7, "dull": -1.4, "peeled": -1.8,
    "peeling": -1.8, "useless": -2.4, "unhelpful": -2.0, "rattles": -1.6, "tore": -2.0,
    "durable": 2.0, "sturdy": 1.9, "hydrating": 1.9, "lightweight": 1.4, "crisp": 1.6, "fresh": 1.4,
    "affordable": 1.8, "comfortable": 2.0, "accurate": 1.6, "soft": 1.2, "glowing": 1.6,
    "premium": 1.5, "quick": 1.1, "crunchy": 1.3, "breathable": 1.6, "disconnecting": -2.0, "disconnects": -2.0, "muffled": -1.7,
    "crushed": -1.8, "noisy": -1.5, "bloated": -1.6, "awkward": -1.6, "value": 0.0,
}
# Phrases whose meaning VADER misses word by word. Applied only while scoring.
PHRASE_FIXES = [(re.compile(pattern, re.I), plain) for pattern, plain in [
    (r"\bnot worth( the money)?\b", "disappointing"), (r"\bstopped working\b", "broken"),
    (r"\bfairly priced\b", "good price"), (r"\btoo strong\b", "unpleasant"),
    (r"\bwould not (buy|recommend|order)\b( it| this)?( again)?", "disappointing"),
    (r"\bexpected (much )?better\b", "disappointing"), (r"\bcame off\b", "broke"),
    (r"\bgreat value\b", "great"), (r"\bgood value\b", "good"), (r"\bworth the money\b", "worth it, happy"),
]]
CLAUSE_SPLIT = re.compile(
    r"(?<=[.!?])\s+|[;\n]+|,?\s+\b(?:but|however|although|though|whereas|except that)\b\s+", re.I
)
THRESHOLD = 0.25


@lru_cache
def _vader() -> SentimentIntensityAnalyzer:
    analyzer = SentimentIntensityAnalyzer()
    analyzer.lexicon.update(PRODUCT_LEXICON)
    return analyzer


@lru_cache
def _pipeline():
    from transformers import pipeline  # optional dependency

    return pipeline("sentiment-analysis", model=get_settings().transformer_model, top_k=None)


def check_backend() -> None:
    """Load the optional model at startup, so a bad setup shows up before anyone submits a review."""
    if get_settings().sentiment_backend == "transformer":
        _pipeline()


def clauses(text: str) -> list[str]:
    return [c.strip(" ,.") for c in CLAUSE_SPLIT.split(text) if len(c.strip(" ,.")) > 2]


def score_clause(text: str) -> tuple[float, float | None]:
    """Return (score from -1 to 1, model probability or None)."""
    if get_settings().sentiment_backend == "transformer":
        # Without a limit, a long clause overruns the model's 512 tokens and raises.
        result = _pipeline()([text[:1500]], truncation=True, max_length=512)[0]
        probs = {r["label"].lower(): r["score"] for r in result}
        positive = probs.get("positive", probs.get("label_2", 0))
        negative = probs.get("negative", probs.get("label_0", 0))
        return positive - negative, max(probs.values())
    # VADER's compound score is not a probability, so no confidence is reported.
    for pattern, plain in PHRASE_FIXES:
        text = pattern.sub(plain, text)
    return _vader().polarity_scores(text)["compound"], None


def model_name() -> str:
    s = get_settings()
    return s.transformer_model if s.sentiment_backend == "transformer" else "vader+product-lexicon"


def polarity(score: float) -> str:
    return "positive" if score >= THRESHOLD else "negative" if score <= -THRESHOLD else "neutral"


def classify(text: str) -> dict:
    scored = [(c, *score_clause(c)) for c in clauses(text) or [text]]
    pos = [c for c, s, _ in scored if s >= THRESHOLD]
    neg = [c for c, s, _ in scored if s <= -THRESHOLD]
    opinionated = [s for _, s, _ in scored if abs(s) >= THRESHOLD]
    score = sum(opinionated) / len(opinionated) if opinionated else 0.0
    label = "mixed" if pos and neg else "positive" if pos else "negative" if neg else "neutral"
    probs = [p for _, _, p in scored if p is not None]
    return {
        "label": label,
        "score": round(score, 3),
        "confidence": round(sum(probs) / len(probs), 3) if probs else None,
        "model": model_name(),
        "statements": {"positive": pos, "negative": neg},
        "scored": [(c, s) for c, s, _ in scored],
    }
