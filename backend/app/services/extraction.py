"""Reads product details from a link, politely.

- Large marketplaces whose terms forbid automated collection are never fetched.
- robots.txt is obeyed, and a bot check or login wall is treated as a "no".
- Only public addresses are contacted, including after redirects.
- Nothing is guessed: a field that is not on the page stays empty.
"""
import ipaddress
import json
import re
import socket
from datetime import date
from urllib.parse import unquote, urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from ..config import get_settings

AGENT = "ReviewIntelBot/1.0 (student project; respects robots.txt)"
NO_FETCH = {"amazon": "Amazon", "amzn": "Amazon", "flipkart": "Flipkart", "myntra": "Myntra", "nykaa": "Nykaa"}
MAX_BYTES = 2_000_000


class ExtractionError(Exception):
    pass


def check_public_url(url: str) -> str:
    parts = urlparse(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ExtractionError("Enter a full link starting with http:// or https://.")
    if parts.port not in (None, 80, 443):
        raise ExtractionError("That link uses an unusual port.")
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(parts.hostname, None)}
    except (socket.gaierror, UnicodeError):
        raise ExtractionError("That website could not be found.")
    if not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses):
        raise ExtractionError("Links to local or private addresses are not allowed.")
    return url.strip()


def marketplace(host: str) -> str | None:
    return next((NO_FETCH[label] for label in host.lower().split(".") if label in NO_FETCH), None)


def from_link_text(url: str) -> dict:
    """What can be learned from the address itself, without requesting the page."""
    parts = [unquote(p) for p in urlparse(url).path.split("/") if p]
    slugs = [p for p in parts if "-" in p and len(p) > 8]
    name = re.sub(r"\s+", " ", max(slugs, key=len).replace("-", " ")).strip().title() if slugs else ""
    return {"name": name}


def _robots(client: httpx.Client, url: str) -> httpx.Response:
    """Fetch robots.txt, following redirects one checked hop at a time."""
    target = urljoin(url, "/robots.txt")
    for _ in range(4):
        check_public_url(target)
        res = client.get(target)
        if not res.is_redirect:
            return res
        target = urljoin(target, res.headers.get("location", ""))
    raise ExtractionError("This site did not let us check its crawling rules, so the page was not read.")


def _fetch(url: str) -> tuple[str, str]:
    with httpx.Client(headers={"User-Agent": AGENT}, timeout=12, follow_redirects=False) as client:
        for _ in range(4):
            check_public_url(url)
            if marketplace(urlparse(url).hostname):
                raise ExtractionError("That link leads to a marketplace that does not allow automated reading.")
            robots = _robots(client, url)
            if robots.status_code == 200:
                rules = RobotFileParser()
                rules.parse(robots.text.splitlines())
                if not rules.can_fetch(AGENT, url):
                    raise ExtractionError("This site asks automated tools not to read that page.")
            elif robots.status_code in (401, 403) or robots.status_code >= 500:
                raise ExtractionError("This site did not let us check its crawling rules, so the page was not read.")
            with client.stream("GET", url) as res:
                if res.is_redirect:
                    url = urljoin(url, res.headers.get("location", ""))
                    continue
                if res.status_code != 200:
                    raise ExtractionError(f"The site refused the request (status {res.status_code}).")
                if "html" not in res.headers.get("content-type", ""):
                    raise ExtractionError("That link is not a web page.")
                body = b""
                for chunk in res.iter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        break
                return url, body.decode(res.encoding or "utf-8", errors="replace")
    raise ExtractionError("The link redirected too many times.")


def _walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _text(value) -> str:
    if isinstance(value, dict):
        value = value.get("name") or value.get("url") or ""
    if isinstance(value, list):
        return _text(value[0]) if value else ""
    return str(value or "").strip()


def guess_category(text: str) -> str:
    words = {
        "Beauty and Skincare": r"serum|moisturi|sunscreen|face wash|skin|lipstick",
        "Personal Care": r"shampoo|soap|toothpaste|deodorant|trimmer",
        "Electronics": r"headphone|earbud|speaker|phone|laptop|charger|watch|camera",
        "Fashion and Clothing": r"shirt|kurta|jeans|dress|jacket|shoe|sneaker",
        "Food and Beverages": r"coffee|tea|snack|chocolate|muesli|sauce",
        "Health and Wellness": r"protein|vitamin|supplement|yoga",
        "Home and Lifestyle": r"bedsheet|lamp|cooker|mixer|bottle|mattress|candle",
        "Accessories": r"bag|wallet|backpack|belt|sunglass",
    }
    return next((c for c, p in words.items() if re.search(rf"\b(?:{p})", text, re.I)), "Other")


def parse_html(html: str, url: str) -> tuple[dict, list[dict]]:
    """Pull product fields from JSON-LD and Open Graph tags. Also returns published reviews."""
    soup = BeautifulSoup(html, "html.parser")
    product: dict = {}
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except json.JSONDecodeError:
            continue
        for node in _walk(data):
            kinds = node.get("@type")
            kinds = kinds if isinstance(kinds, list) else [kinds]
            if not product and ("Product" in kinds or "ProductGroup" in kinds):
                product = node
    meta = lambda key: (soup.find("meta", property=key) or soup.find("meta", attrs={"name": key}) or {}).get("content", "")

    name = _text(product.get("name")) or meta("og:title")
    description = _text(product.get("description")) or meta("og:description") or meta("description")
    offers = product.get("offers") or {}
    offers = offers[0] if isinstance(offers, list) and offers else offers
    price = offers.get("price") or offers.get("lowPrice") or meta("product:price:amount")
    try:
        price = float(str(price).replace(",", "")) if price else None
    except ValueError:
        price = None

    specs = [{"name": _text(p.get("name")), "value": _text(p.get("value"))}
             for p in product.get("additionalProperty", []) if isinstance(p, dict)]
    for key in ("material", "color", "sku", "model", "size", "weight"):
        if _text(product.get(key)):
            specs.append({"name": key.title(), "value": _text(product.get(key))})

    variants = [_text(v.get("name")) for v in product.get("hasVariant", []) if isinstance(v, dict)]
    reviews = []
    raw = product.get("review") or []
    for r in raw if isinstance(raw, list) else [raw]:
        if not isinstance(r, dict) or not _text(r.get("reviewBody")):
            continue
        rating = (r.get("reviewRating") or {}).get("ratingValue")
        try:
            when = date.fromisoformat(str(r.get("datePublished", ""))[:10])
        except ValueError:
            when = None
        try:
            rating = round(float(rating)) if rating else None
        except ValueError:
            rating = None
        reviews.append({"author": _text(r.get("author")) or "Anonymous", "body": _text(r.get("reviewBody"))[:5000],
                        "rating": rating if rating and 1 <= rating <= 5 else None, "date": when})

    image = _text(product.get("image")) or meta("og:image")
    fields = {
        "name": name[:300],
        "brand": _text(product.get("brand"))[:120],
        "description": description[:5000],
        "price": price,
        "currency": offers.get("priceCurrency") or meta("product:price:currency") or "INR",
        "image_url": urljoin(url, image) if image else "",
        "specs": [s for s in specs if s["name"] and s["value"]][:40],
        "variants": [v for v in variants if v][:30],
        "category": guess_category(f"{name} {_text(product.get('category'))} {description[:300]}"),
    }
    return fields, reviews


def source_allowed(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    allowed = [d.strip().lower() for d in get_settings().review_source_domains.split(",") if d.strip()]
    return not marketplace(host) and any(host == d or host.endswith("." + d) for d in allowed)


def preview(url: str) -> dict:
    url = url.strip()
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ExtractionError("Enter a full link starting with http:// or https://.")
    # A marketplace link is never requested, so there is no address to check.
    if not marketplace(parts.hostname):
        check_public_url(url)
    host = parts.hostname.removeprefix("www.")
    blank = {"name": "", "brand": "", "description": "", "price": None, "currency": "INR",
             "image_url": "", "specs": [], "variants": [], "category": "Other"}
    result = {**blank, "url": url, "domain": host}
    shop = marketplace(host)
    if shop:
        guess = from_link_text(url)
        result.update(guess, category=guess_category(guess["name"]), method="link-only", message=(
            f"{shop} does not allow automated reading of its pages, so nothing was fetched. "
            "The name below comes from the link itself. Please check it and fill in the rest."))
        return result
    try:
        final_url, html = _fetch(url)
        if re.search(r"captcha|are you a robot|access denied", html[:5000], re.I):
            raise ExtractionError("The site showed a bot check, so the page was not read.")
        fields, _ = parse_html(html, final_url)
        if not fields["name"]:
            raise ExtractionError("No product details were published on that page.")
        result.update(fields, method="page-metadata",
                      message="Read from the page's published product data. Please check it before saving.")
    except (ExtractionError, httpx.HTTPError) as exc:
        reason = str(exc) if isinstance(exc, ExtractionError) else "The site did not respond."
        guess = from_link_text(url)
        result.update(guess, category=guess_category(guess["name"]), method="link-only",
                      message=f"{reason} Enter the details yourself.")
    return result


def published_reviews(url: str) -> list[dict]:
    final_url, html = _fetch(check_public_url(url))
    if not source_allowed(final_url):
        raise ExtractionError("The page redirected to a domain that is not on the permitted list.")
    return parse_html(html, final_url)[1]
