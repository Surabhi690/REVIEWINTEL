"""Four-way sentiment: positive, negative, neutral, mixed.

A review is split into clauses first ("lovely texture but the pump leaked" is two
opinions). If clear praise and a clear complaint both appear, the review is mixed
instead of being averaged into something it isn't.
"""
import logging
import math
import re
import threading
from functools import lru_cache

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from ..config import get_settings

log = logging.getLogger(__name__)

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


# A transformer reads at most 512 tokens. Long clauses are cut into windows of about 250 tokens,
# scored separately and averaged, so the end of a long review is not silently ignored.
WINDOW_CHARS = 1000
MAX_WINDOWS = 8
FALLBACK_NOTE = "vader+product-lexicon (transformer unavailable)"
_POSITIVE, _NEGATIVE, _NEUTRAL = {"positive", "pos", "label_2"}, {"negative", "neg", "label_0"}, {"neutral", "neu", "label_1"}

_lock = threading.Lock()
_loaded: dict = {"model": None, "pipe": None, "error": None}


class ModelUnavailable(Exception):
    """The optional model cannot be used; the caller falls back to VADER."""


def _probabilities(result: list[dict]) -> dict[str, float]:
    """Turn one model output ([{label, score}, ...]) into positive, negative and neutral probabilities."""
    probs = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
    for item in result:
        label, value = str(item["label"]).lower(), float(item["score"])
        if not math.isfinite(value):
            raise ModelUnavailable("The model returned a score that is not a number.")
        if label in _POSITIVE:
            probs["positive"] += value
        elif label in _NEGATIVE:
            probs["negative"] += value
        elif label in _NEUTRAL:
            probs["neutral"] += value
        else:
            raise ModelUnavailable(f"The model uses a label this app does not know: {item['label']!r}.")
    return probs


def _pipeline():
    """The transformers pipeline, or None once loading has failed (the reason is kept for status())."""
    name = get_settings().transformer_model
    with _lock:
        if _loaded["model"] == name:
            return _loaded["pipe"]
        pipe, error = None, None
        try:
            from transformers import pipeline  # optional dependency

            pipe = pipeline("sentiment-analysis", model=name, top_k=None)
            _probabilities(pipe(["Good."], truncation=True, max_length=512)[0])  # warms up and checks the labels
        except ImportError:
            pipe, error = None, "The optional packages are missing. Run: pip install -r requirements-ml.txt"
        except Exception as exc:  # download refused, no disk space, wrong model name, odd labels...
            pipe, error = None, f"The model {name!r} could not be loaded ({type(exc).__name__}: {str(exc)[:160]})."
        _loaded.update(model=name, pipe=pipe, error=error)
        if error:
            log.warning("Sentiment falls back to VADER. %s", error)
        return pipe


def _record_failure(exc: Exception) -> None:
    with _lock:
        _loaded["error"] = f"The model failed while scoring a review ({type(exc).__name__}: {str(exc)[:160]})."
    log.warning("Sentiment falls back to VADER for this review. %s", _loaded["error"])


def check_backend() -> None:
    """Load the optional model at startup so a bad setup is reported once, in the log, and not mid-request."""
    wanted = get_settings().sentiment_backend
    if wanted == "transformer":
        if _pipeline() is not None:
            log.info("Sentiment backend: transformer (%s)", get_settings().transformer_model)
    elif wanted != "lexicon":
        log.warning("SENTIMENT_BACKEND=%r is not recognised. Using the VADER lexicon.", wanted)


def status() -> dict:
    """What is actually scoring reviews, and why, if it is not what was asked for."""
    s = get_settings()
    wants_model = s.sentiment_backend == "transformer"
    ready = wants_model and _pipeline() is not None
    reason = None
    if wants_model and not ready:
        reason = _loaded["error"]
    elif s.sentiment_backend not in ("lexicon", "transformer"):
        reason = f"SENTIMENT_BACKEND={s.sentiment_backend!r} is not recognised."
    return {"configured": s.sentiment_backend, "active": "transformer" if ready else "lexicon",
            "model": s.transformer_model if ready else "vader+product-lexicon", "fallback_reason": reason}


def windows(text: str) -> list[str]:
    """Cut text into pieces short enough for the model, breaking between words."""
    words, pieces, current = text.split(), [], ""
    for word in words:
        if current and len(current) + 1 + len(word) > WINDOW_CHARS:
            pieces.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    pieces.append(current)
    return pieces[:MAX_WINDOWS] or [""]


def clauses(text: str) -> list[str]:
    return [c.strip(" ,.") for c in CLAUSE_SPLIT.split(text) if len(c.strip(" ,.")) > 2]


def _score_with_model(pipe, parts: list[str]) -> list[tuple[str, float, float | None]]:
    """Score every clause in one batch. Raises if the model misbehaves, so classify() can fall back."""
    pieces = [windows(part) for part in parts]
    flat = [w for group in pieces for w in group]
    results = pipe(flat, truncation=True, max_length=512, batch_size=16)
    if len(results) != len(flat):
        raise ModelUnavailable("The model returned the wrong number of results.")
    probs, scored, at = [_probabilities(r) for r in results], [], 0
    for part, group in zip(parts, pieces):
        chunk = probs[at:at + len(group)]
        weights = [max(len(w), 1) for w in group]
        mean = {k: sum(p[k] * w for p, w in zip(chunk, weights)) / sum(weights) for k in chunk[0]}
        scored.append((part, mean["positive"] - mean["negative"], max(mean.values())))
        at += len(group)
    return scored


def _score_with_vader(parts: list[str]) -> list[tuple[str, float, None]]:
    scored = []
    for part in parts:
        text = part
        for pattern, plain in PHRASE_FIXES:  # applied only while scoring; the original wording is kept
            text = pattern.sub(plain, text)
        # VADER's compound score is not a probability, so no confidence is reported.
        scored.append((part, _vader().polarity_scores(text)["compound"], None))
    return scored


def polarity(score: float) -> str:
    return "positive" if score >= THRESHOLD else "negative" if score <= -THRESHOLD else "neutral"


def classify(text: str) -> dict:
    """Label one review. VADER is the default and the fallback; the transformer is used only when asked
    for and working. The result says which one actually produced it."""
    parts = clauses(text) or [text]
    scored, model = None, "vader+product-lexicon"
    if get_settings().sentiment_backend == "transformer":
        pipe = _pipeline()
        if pipe is not None:
            try:
                scored, model = _score_with_model(pipe, parts), get_settings().transformer_model
            except Exception as exc:  # one bad batch must not stop a review from being saved
                _record_failure(exc)
        if scored is None:
            model = FALLBACK_NOTE
    if scored is None:
        scored = _score_with_vader(parts)
    pos = [c for c, s, _ in scored if s >= THRESHOLD]
    neg = [c for c, s, _ in scored if s <= -THRESHOLD]
    opinionated = [s for _, s, _ in scored if abs(s) >= THRESHOLD]
    score = sum(opinionated) / len(opinionated) if opinionated else 0.0
    label = "mixed" if pos and neg else "positive" if pos else "negative" if neg else "neutral"
    probs = [p for _, _, p in scored if p is not None]
    return {
        "label": label,
        "score": round(score, 3),
        # Mean over clauses of the model's own top-class probability. Not calibrated, not an accuracy.
        "confidence": round(sum(probs) / len(probs), 3) if probs else None,
        "model": model,
        "statements": {"positive": pos, "negative": neg},
        "scored": [(c, s) for c, s, _ in scored],
    }
