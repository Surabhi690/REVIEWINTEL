"""Product verdict, comparison, business insights and question answering.

All of it is derived from stored reviews and carries the IDs of the reviews behind it.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..models import Product, Review
from ..services import analytics
from . import llm

ACTIONS = {
    "Packaging": "Check the seal, pump and outer box with the packing team and inspect a recent batch.",
    "Delivery": "Compare courier partners and dispatch times for the affected orders.",
    "Durability": "Pull returned units, find the common failure point and raise it with the manufacturer.",
    "Quality": "Run a quality check on the current batch and compare it with earlier ones.",
    "Pricing": "Review price against close competitors, or explain more clearly what the price includes.",
    "Value for Money": "Test a smaller pack or bundle and see whether value complaints fall.",
    "Customer Service": "Audit recent support tickets for response time and unresolved refunds.",
    "Performance": "Reproduce the reported problem and check whether the listing overstates results.",
    "Battery": "Verify battery capacity and standby drain on current stock.",
    "Fit": "Recheck the size chart against measured garments.",
}
MIN_MENTIONS = 3


def _split(table: list[dict]) -> tuple[list[dict], list[dict]]:
    loved = sorted((a for a in table if a["positive"] >= MIN_MENTIONS and a["positive"] > a["negative"]),
                   key=lambda a: -a["positive"])
    disliked = sorted((a for a in table if a["negative"] >= MIN_MENTIONS and a["negative"] >= 0.4 * a["positive"]),
                      key=lambda a: -a["negative"])
    return loved[:4], disliked[:4]


def _share(reviews: list[Review], label: str) -> float:
    return sum(analytics.label_of(r) == label for r in reviews) / len(reviews) if reviews else 0.0


def _recent_change(reviews: list[Review], today: date) -> str | None:
    recent = analytics.between(reviews, today - timedelta(days=89), today)
    before = analytics.between(reviews, today - timedelta(days=179), today - timedelta(days=90))
    if len(recent) < 8 or len(before) < 8:
        return None
    diff = 100 * (_share(recent, "negative") - _share(before, "negative"))
    sizes = f"({len(recent)} reviews in the last 90 days, {len(before)} in the 90 before)"
    if abs(diff) < 8:
        return f"The share of negative reviews has stayed about the same {sizes}."
    return f"Negative reviews are {'up' if diff > 0 else 'down'} {abs(diff):.0f} points {sizes}."


def _join(names: list[str]) -> str:
    names = [n.lower() for n in names]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _provenance(result: llm.Result | None, what: str, computed_from: str) -> tuple[str, str]:
    """(who wrote it, one plain sentence saying so). Anything the model did not produce is labelled as computed."""
    if result is not None and result.ok and not result.insufficient:
        return "language model", f"{what} written by a language model. Each [#number] opens the review behind it."
    note = f"{what} computed from {computed_from}."
    if result is not None and result.insufficient:
        note += " The language model said the reviews do not say enough."
    elif result is not None and result.status != "not_configured":
        note += f" {result.note(what.lower())}"
    return f"computed from {computed_from}", note


def product_verdict(product: Product, reviews: list[Review], limits: dict, today: date | None = None,
                    use_llm: bool = True) -> dict:
    today = today or date.today()
    stats = analytics.summarise(reviews)
    level = analytics.evidence(stats["total"], limits)
    table = analytics.aspect_table(reviews)
    loved, disliked = _split(table)
    enough = stats["total"] >= limits["limited"]
    point = lambda a, kind: {"aspect": a["aspect"], "count": a[kind], "review_ids": a[f"{kind}_ids"][:5]}

    if not enough:
        summary = (f"There are only {stats['total']} reviews, which is too few to judge this product. "
                   "Read them individually.")
    else:
        parts = [f"{stats['positive']} of {stats['total']} reviews are positive and {stats['negative']} negative."]
        if loved:
            parts.append(f"People most often praise {_join([a['aspect'] for a in loved[:2]])}.")
        if disliked:
            parts.append(f"Repeated complaints concern {_join([a['aspect'] for a in disliked[:2]])}.")
        change = _recent_change(reviews, today)
        if change:
            parts.append(change)
        summary = " ".join(parts)

    consider = [f"{a['negative']} reviewers raised problems with {a['aspect'].lower()}." for a in disliked]
    if stats["sample"]:
        consider.append(f"{stats['sample']} of these reviews are synthetic sample data made for demonstration.")

    weak = [a["aspect"] for a in table if a["mentions"] < MIN_MENTIONS]
    if not any(a["aspect"] == "Durability" for a in table):
        weak.append("Durability")

    cited = list(dict.fromkeys(i for a in loved for i in a["positive_ids"][:4]))
    cited += [i for a in disliked for i in a["negative_ids"][:4] if i not in cited]
    by_id = {r.id: r for r in reviews}
    complaint_pool = [r for r in sorted(reviews, key=lambda r: r.original_date or date.min, reverse=True)
                      if analytics.label_of(r) in ("negative", "mixed")][:40]
    written = recurring = None
    if enough and use_llm and llm.enabled():
        with ThreadPoolExecutor(max_workers=2) as pool:  # two independent calls, so the first visit waits once
            first = pool.submit(llm.summarise, product.name, [(i, by_id[i].body) for i in cited[:24]])
            second = pool.submit(llm.complaints, product.name, [(r.id, r.body) for r in complaint_pool]
                                 ) if len(complaint_pool) >= 4 else None
            written, recurring = first.result(), second.result() if second else None
    summary_by, summary_note = _provenance(written, "Summary", "review counts")
    complaints_by, complaints_note = _provenance(recurring, "Recurring complaints", "keyword counts")
    complaints_note = complaints_note.replace(
        "Each [#number] opens the review behind it.",
        "The app counts the reviews behind each theme itself; each count opens them.")
    use_written = written is not None and written.ok and written.text
    computed_complaints = [{"theme": a["aspect"], "count": a["negative"], "review_ids": a["negative_ids"][:5]}
                           for a in disliked]

    return {
        "evidence": level,
        "review_count": stats["total"],
        "summary": written.text if use_written else summary,
        "written_by": summary_by,
        "note": summary_note if use_llm else "",
        "cited_ids": written.ids if use_written else [],
        "complaints": {"written_by": complaints_by, "note": complaints_note,
                       "items": recurring.items if recurring is not None and recurring.ok and recurring.items
                       else computed_complaints} if enough else None,
        "loved": [point(a, "positive") for a in loved] if enough else [],
        "disliked": [point(a, "negative") for a in disliked] if enough else [],
        "consider": consider if enough else [],
        "insufficient": sorted(set(weak)),
    }


def compare_summary(items: list[dict]) -> str:
    thin = [i["name"] for i in items if i["evidence"] == "Insufficient evidence"]
    usable = [i for i in items if i["evidence"] != "Insufficient evidence"]
    if len(usable) < 2:
        return f"Not enough reviews to compare fairly. Too few for: {', '.join(thin)}."
    lines = []
    best = max(usable, key=lambda i: i["stats"]["percent"]["positive"])
    lines.append(f"{best['name']} has the highest share of positive reviews: "
                 f"{best['stats']['positive']} of {best['stats']['total']}.")
    for item in usable:
        if item["disliked"]:
            top = item["disliked"][0]
            lines.append(f"The main complaint about {item['name']} is {top['aspect'].lower()} "
                         f"({top['count']} mentions).")
    if thin:
        lines.append(f"Left out for lack of reviews: {', '.join(thin)}.")
    return " ".join(lines)


def insights_for(product: Product, reviews: list[Review], today: date | None = None) -> list[dict]:
    today = today or date.today()
    recent = analytics.between(reviews, today - timedelta(days=59), today)
    before = analytics.between(reviews, today - timedelta(days=119), today - timedelta(days=60))
    table = {a["aspect"]: a for a in analytics.aspect_table(recent)}
    old = {a["aspect"]: a for a in analytics.aspect_table(before)}
    found = []

    def add(title, explanation, metrics, ids, severity, action, period="Last 60 days"):
        if ids:
            found.append({"product_id": product.id, "title": title, "explanation": explanation,
                          "metrics": metrics, "review_count": len(set(ids)), "period": period,
                          "severity": severity, "action": action, "example_ids": list(dict.fromkeys(ids))[:4]})

    for name, row in table.items():
        prev = old.get(name, {}).get("negative", 0)
        now = row["negative"]
        if now >= 4 and now >= 1.5 * max(prev, 1):
            add(f"{name} complaints are rising for {product.name}",
                f"{now} negative mentions in the last 60 days against {prev} in the 60 days before.",
                {"negative_now": now, "negative_before": prev}, row["negative_ids"],
                "high" if now >= 8 else "medium",
                ACTIONS.get(name, "Read the linked reviews and agree an owner for the fix."))
        elif prev >= 4 and now <= 0.6 * prev and len(recent) >= len(before) * 0.7:
            add(f"{name} complaints have eased for {product.name}",
                f"Negative mentions fell from {prev} to {now}.",
                {"negative_now": now, "negative_before": prev}, row["positive_ids"] or row["negative_ids"],
                "low", "Note what changed so it can be kept and repeated.")

    if len(recent) >= 8 and len(before) >= 8:
        drop = 100 * (_share(before, "positive") - _share(recent, "positive"))
        if drop >= 12:
            add(f"Satisfaction is falling for {product.name}",
                f"The positive share dropped {drop:.0f} points between the two periods.",
                {"positive_share_now": round(100 * _share(recent, "positive")),
                 "positive_share_before": round(100 * _share(before, "positive"))},
                [r.id for r in recent if analytics.label_of(r) == "negative"], "high",
                "Read the recent negative reviews and check what changed in the batch, price or courier.")

    for row in analytics.aspect_table(reviews)[:6]:
        if row["positive"] >= 8 and row["positive"] >= 4 * max(row["negative"], 1):
            add(f"{product.name} is consistently praised for {row['aspect'].lower()}",
                f"{row['positive']} positive mentions against {row['negative']} negative.",
                {"positive": row["positive"], "negative": row["negative"]}, row["positive_ids"],
                "low", f"Use {row['aspect'].lower()} in product pages and campaigns, in customers' own terms.",
                "All time")
        if row["aspect"] == "Pricing" and row["negative"] >= 5:
            add(f"Price is a recurring concern for {product.name}",
                f"{row['negative']} of {row['mentions']} price mentions are negative.",
                {"negative": row["negative"], "mentions": row["mentions"]}, row["negative_ids"],
                "medium", ACTIONS["Pricing"], "All time")
    return found


def answer(question: str, reviews: list[Review]) -> dict:
    """Retrieve the closest reviews, then let the model (if any) answer from them alone."""
    none = {"reviews": [], "written_by": "none", "note": "", "cited_ids": []}
    if not reviews:
        return {"answer": "There are no reviews to answer from yet.", **none}
    matrix = TfidfVectorizer(stop_words="english", sublinear_tf=True).fit_transform(
        [question] + [r.body for r in reviews])
    sims = cosine_similarity(matrix[0], matrix[1:])[0]
    hits = [reviews[i] for i in sims.argsort()[::-1][:8] if sims[i] > 0.05]
    if not hits:
        return {"answer": "None of the reviews talk about that, so there is not enough evidence to answer.", **none}
    result = llm.answer(question, [(r.id, r.body) for r in hits])
    written_by, note = _provenance(result, "Answer", "the closest reviews")
    if result.ok and result.text:
        text, cited = result.text, result.ids
    elif result.ok:  # the model looked and found nothing relevant
        text, cited = "The language model found that the closest reviews do not contain enough to answer this.", []
        written_by = "language model"
    else:
        stats = analytics.summarise(hits)
        text, cited = (f"{len(hits)} reviews touch on this: {stats['positive']} positive, {stats['negative']} negative, "
                       f"{stats['mixed']} mixed, {stats['neutral']} neutral. They are listed below."), []
        written_by = "retrieval only"
    return {"answer": text, "reviews": [r.id for r in hits], "written_by": written_by, "note": note, "cited_ids": cited}
