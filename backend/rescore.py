"""Scores every existing review again with the sentiment backend in backend/.env.

    python rescore.py

Use it after switching SENTIMENT_BACKEND, so reviews written earlier match the new backend. It keeps
accounts, reviews, moderation decisions and uploads, and only recomputes the analysis (sentiment, aspects,
quality flags), then rebuilds the admin insights. `python seed.py --reset`, by contrast, deletes everything.
"""
from sqlalchemy import select

from app.ai import sentiment
from app.database import SessionLocal, init_db
from app.models import Product, Review
from app.routers.admin import regenerate
from app.services.analysis import analyse

init_db()
sentiment.check_backend()
state = sentiment.status()
print(f"Scoring with: {state['model']}" + (f"  (requested {state['configured']}: {state['fallback_reason']})" if state["fallback_reason"] else ""))
with SessionLocal() as db:
    reviews = db.scalars(select(Review).order_by(Review.id)).all()
    for n, review in enumerate(reviews, 1):
        # Sample data skips the similar-review search, as seed.py does, so it is not flagged as copies of itself.
        analyse(db, review, db.get(Product, review.product_id), check_similar=not review.is_synthetic)
        if n % 50 == 0:
            db.commit()
            print(f"  {n} of {len(reviews)}")
    db.commit()
    print(f"Rescored {len(reviews)} reviews. Rebuilt {regenerate(db)} insights.")
