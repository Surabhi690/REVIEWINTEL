"""Aspect detection.

General aspects apply to every product. The category adds its own (battery for
electronics, fit for clothing), which is how the product side informs the review side.
"""
import re

GENERAL = {
    "Quality": r"quality|build|made well|material",
    "Pricing": r"price|pricing|priced|pricey|expensive|overpriced|affordable|cost",
    "Value for Money": r"value|worth|money's|paisa",
    "Packaging": r"packaging|package|packed|box|bottle|pump|seal|wrapper|pouch",
    "Delivery": r"delivery|delivered|shipping|arrived|courier",
    "Durability": r"durab\w*|lasted|lasts|broke|sturdy|flimsy|wear and tear|after (?:a|\d+) (?:week|month)s?",
    "Performance": r"perform\w*|works|working|worked|results?|effective",
    "Design": r"design|looks|colou?r|style|finish",
    "Customer Service": r"customer (?:service|support|care)|support team|refund|replacement|warranty",
    "Ease of Use": r"easy|easier|difficult to use|setup|set up|instructions|to use",
}
BY_CATEGORY = {
    "Beauty and Skincare": {"Skin Feel": r"texture|sticky|greasy|absorb\w*|hydrat\w*|glow\w*",
                            "Skin Reaction": r"breakouts?|irritat\w*|rash|itch\w*|redness",
                            "Fragrance": r"smell|fragrance|scent"},
    "Personal Care": {"Fragrance": r"smell|fragrance|scent", "Skin Reaction": r"irritat\w*|rash|itch\w*|dandruff"},
    "Electronics": {"Battery": r"battery|charg\w*|backup", "Sound": r"sound|bass|audio|mic|volume|noise",
                    "Display": r"display|screen|brightness", "Connectivity": r"bluetooth|connect\w*|pairing|wifi"},
    "Fashion and Clothing": {"Fit": r"fit|fits|fitting|size|sizing|tight|loose",
                             "Fabric": r"fabric|cotton|cloth|stitch\w*|shrunk|shrank|faded"},
    "Food and Beverages": {"Taste": r"taste\w*|flavou?r|sweet|salty|crunchy", "Freshness": r"fresh|stale|expiry|soggy"},
    "Health and Wellness": {"Taste": r"taste\w*|flavou?r", "Effect": r"energy|sleep|digestion|results?"},
    "Home and Lifestyle": {"Noise": r"noise|noisy|quiet|silent", "Cleaning": r"clean\w*|wash\w*"},
    "Accessories": {"Fit": r"fit|fits|strap|size", "Material": r"leather|fabric|metal|zip\w*"},
}


def extract(scored_clauses: list[tuple[str, float]], category: str) -> list[dict]:
    lexicon = {**GENERAL, **BY_CATEGORY.get(category, {})}
    found = {}
    for clause, score in scored_clauses:
        for aspect, pattern in lexicon.items():
            if re.search(rf"\b(?:{pattern})\b", clause, re.I):
                kind = "positive" if score >= 0.2 else "negative" if score <= -0.2 else "neutral"
                found.setdefault((aspect, kind), {"aspect": aspect, "polarity": kind, "snippet": clause})
    return list(found.values())


def spec_mentions(text: str, specs: list[tuple[str, str]]) -> list[str]:
    """Which ingredients, materials or specification terms does the review talk about?"""
    terms = set()
    for name, value in specs:
        terms.add(name)
        terms.update(v.strip() for v in re.split(r"[,/|]", value))
    return sorted(t for t in terms if 3 < len(t) < 40 and re.search(rf"\b{re.escape(t)}\b", text, re.I))
