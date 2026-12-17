"""Key phrases, topics, similarity and review quality checks."""
import hashlib
import re
from collections import Counter

from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

STOP = set(ENGLISH_STOP_WORDS) | {"product", "really", "just", "bit", "got", "use", "used", "using", "would"}


def fingerprint(text: str) -> str:
    return hashlib.sha256(re.sub(r"\W+", "", text.lower()).encode()).hexdigest()


def key_phrases(text: str, limit: int = 6) -> list[str]:
    words = re.findall(r"[a-z']+", text.lower())
    grams = [f"{a} {b}" for a, b in zip(words, words[1:]) if a not in STOP and b not in STOP]
    singles = [w for w, _ in Counter(w for w in words if w not in STOP and len(w) > 3).most_common()]
    seen: list[str] = list(dict.fromkeys(grams))[: limit // 2 + 1]
    for word in singles:
        if len(seen) >= limit:
            break
        if not any(word in phrase for phrase in seen):
            seen.append(word)
    return seen


def nearest(text: str, others: list[tuple[int, str]]) -> tuple[int | None, float]:
    """Closest existing review by character n-grams, to catch near-copies."""
    if not others:
        return None, 0.0
    matrix = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit_transform([text] + [t for _, t in others])
    sims = cosine_similarity(matrix[0], matrix[1:])[0]
    best = int(sims.argmax())
    return others[best][0], float(sims[best])


def quality(text: str, rating: int | None, label: str, aspect_count: int) -> dict:
    words = len(text.split())
    return {
        "word_count": words,
        "detail": "detailed" if words >= 35 and aspect_count >= 2 else "moderate" if words >= 15 else "brief",
        "aspects_covered": aspect_count,
        "rating_matches_text": not (rating and ((rating >= 4 and label == "negative")
                                                or (rating <= 2 and label == "positive"))),
    }


def suspicious_flags(text: str, check: dict, similar_id: int | None, similarity: float,
                     recent_by_author: int) -> list[str]:
    """Reasons for a person to take a look. None of these means a review is fake."""
    flags = []
    if similarity >= 0.9 and similar_id:
        flags.append(f"Nearly identical to review #{similar_id}")
    if recent_by_author >= 5:
        flags.append(f"Author posted {recent_by_author} reviews in the last 24 hours")
    if not check["rating_matches_text"]:
        flags.append("Star rating and written text disagree")
    if re.search(r"https?://|www\.|\b\d{10}\b", text):
        flags.append("Contains a link or phone number")
    return flags


def topics(texts: list[str], count: int = 4) -> list[dict]:
    """NMF topic model over complaint or praise sentences."""
    if len(texts) < 8:
        return []
    vectorizer = TfidfVectorizer(stop_words=list(STOP), ngram_range=(1, 2), min_df=2, max_features=600)
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError:  # nothing left after filtering
        return []
    count = min(count, matrix.shape[1])
    model = NMF(n_components=count, init="nndsvda", random_state=7, max_iter=600)
    weights = model.fit_transform(matrix)
    names = vectorizer.get_feature_names_out()
    sizes = Counter(weights.argmax(axis=1))
    return sorted(
        ({"terms": [names[i] for i in row.argsort()[::-1][:4]], "size": sizes.get(k, 0)}
         for k, row in enumerate(model.components_)),
        key=lambda t: -t["size"],
    )
