"""CSV and PDF exports."""
import csv
import io
from collections import Counter
from datetime import date

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AIInsight, Product, Review
from . import analytics

TITLES = {
    "products": "Product report", "sentiment": "Sentiment report", "reviews": "Review dataset",
    "insights": "AI insights", "monthly": "Monthly analytics", "negative": "Negative feedback",
    "positive": "Positive feedback",
}


def rows_for(db: Session, kind: str, product_id: int | None = None) -> tuple[list[str], list[list]]:
    names = {p.id: p.name for p in db.scalars(select(Product)).all()}
    reviews = analytics.load(db, product_id, public=False)

    if kind in ("reviews", "negative", "positive"):
        if kind != "reviews":
            reviews = [r for r in reviews if analytics.label_of(r) == kind]
        head = ["ID", "Product", "Date", "Rating", "Sentiment", "Source", "Status", "Synthetic", "Review"]
        return head, [[r.id, names[r.product_id], r.original_date or "Unknown", r.rating or "",
                       analytics.label_of(r), r.source_name, r.status, "yes" if r.is_synthetic else "no", r.body]
                      for r in reviews]
    if kind in ("products", "sentiment"):
        head = ["Product", "Reviews", "Synthetic reviews", "Positive", "Negative", "Neutral", "Mixed", "Avg rating",
                "Latest review"]
        rows = []
        for pid, name in names.items():
            if product_id and pid != product_id:
                continue
            s = analytics.summarise([r for r in reviews if r.product_id == pid])
            rows.append([name, s["total"], s["sample"], s["positive"], s["negative"], s["neutral"], s["mixed"],
                         s["average_rating"] or "", s["latest"] or ""])
        return head, rows
    if kind == "monthly":
        head = ["Month", "Reviews", "Synthetic reviews", "Positive", "Negative", "Neutral", "Mixed"]
        synthetic = Counter(f"{r.original_date:%Y-%m}" for r in reviews if r.is_synthetic and r.original_date)
        return head, [[m["period"], m["total"], synthetic[m["period"]], m["positive"], m["negative"], m["neutral"],
                       m["mixed"]] for m in analytics.timeline(reviews)]
    if kind == "insights":
        query = select(AIInsight)
        if product_id:
            query = query.where(AIInsight.product_id == product_id)
        synthetic = {r.product_id for r in reviews if r.is_synthetic}
        head = ["Severity", "Insight", "Explanation", "Reviews", "Period", "Suggested action", "Synthetic data"]
        return head, [[i.severity, i.title, i.explanation, i.review_count, i.period, i.action,
                       "yes" if i.product_id in synthetic else "no"] for i in db.scalars(query).all()]
    raise KeyError(kind)


def _safe(value) -> str:
    """Stop spreadsheet apps running review text as a formula."""
    value = str(value)
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def to_csv(head: list[str], rows: list[list]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(head)
    writer.writerows([[_safe(v) for v in row] for row in rows])
    return out.getvalue().encode("utf-8-sig")


def to_pdf(title: str, head: list[str], rows: list[list]) -> bytes:
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm)
    styles = getSampleStyleSheet()
    cell = styles["BodyText"]
    cell.fontSize, cell.leading = 8, 10
    esc = lambda v: str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    shown = rows[:400]
    note = f"Generated {date.today():%d %B %Y}. {len(rows)} rows."
    if len(rows) > len(shown):
        note += f" The first {len(shown)} are shown here; the CSV has all of them."
    wide = {"Review": 6, "Explanation": 4, "Suggested action": 4, "Insight": 3, "Product": 2.5}
    weights = [wide.get(h, 1) for h in head]
    widths = [doc.width * w / sum(weights) for w in weights]
    table = Table([[Paragraph(f"<b>{esc(h)}</b>", cell) for h in head]]
                  + [[Paragraph(esc(v)[:700], cell) for v in row] for row in shown],
                  colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#1c2430")),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#d5dae1")),
    ]))
    doc.build([Paragraph(f"REVIEWINTEL: {esc(title)}", styles["Title"]), Paragraph(note, styles["Normal"]),
               Spacer(1, 6 * mm), table])
    return out.getvalue()
