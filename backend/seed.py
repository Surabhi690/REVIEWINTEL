"""Loads demo data. Every product, brand and review here is made up and marked as sample data.

    python seed.py            add demo data to an empty database
    python seed.py --reset    wipe the database first
"""
import random
import sys
from datetime import date, timedelta

from sqlalchemy import func, select, text

from app.ai.text import fingerprint
from app.config import get_settings
from app.database import Base, SessionLocal, engine, init_db
from app.models import (Admin, Brand, ExternalReview, Product, ProductSpecification, Review, User,
                        UserPreference)
from app.routers.admin import regenerate
from app.security import hash_password
from app.services.analysis import analyse

# name, brand, category, price, description, specs, review count, {aspect: share of praise}
PRODUCTS = [
    ("Niacinamide 10% Face Serum", "Varnika", "Beauty and Skincare", 549,
     "A light water-based serum with niacinamide and zinc.",
     {"Ingredients": "Niacinamide, Zinc PCA, Glycerin", "Volume": "30 ml", "Skin type": "Oily, Combination"}, 72,
     {"Skin Feel": .88, "Packaging": .3, "Performance": .8, "Skin Reaction": .35, "Value for Money": .75}),
    ("Mineral Sunscreen SPF 50", "Varnika", "Beauty and Skincare", 499,
     "Broad spectrum sunscreen with zinc oxide.",
     {"Ingredients": "Zinc Oxide, Aloe Vera", "Volume": "50 g", "SPF": "50"}, 46,
     {"Skin Feel": .45, "Packaging": .7, "Performance": .8, "Fragrance": .6, "Pricing": .4}),
    ("Pulse Buds 2 Wireless Earbuds", "Northwave", "Electronics", 2299,
     "True wireless earbuds with a charging case.",
     {"Battery": "32 hours with case", "Bluetooth": "5.3", "Water resistance": "IPX4"}, 118,
     {"Sound": .9, "Battery": .7, "Connectivity": .5, "Durability": .35, "Value for Money": .85, "Delivery": .7}),
    ("Orbit S Smartwatch", "Northwave", "Electronics", 3499, "Fitness watch with an AMOLED display.",
     {"Display": "1.43 inch AMOLED", "Battery": "7 days", "Sensors": "Heart rate, SpO2"}, 64,
     {"Display": .9, "Battery": .4, "Performance": .55, "Design": .85, "Customer Service": .3}),
    ("Everyday Cotton Kurta", "Loomleaf", "Fashion and Clothing", 899, "Straight cut kurta in handloom cotton.",
     {"Fabric": "Cotton", "Fit": "Regular", "Care": "Machine wash cold"}, 52,
     {"Fabric": .8, "Fit": .5, "Design": .9, "Durability": .55, "Pricing": .7}),
    ("Trailfold 28L Backpack", "Hillrun", "Accessories", 1799, "Laptop backpack with a rain cover.",
     {"Capacity": "28 L", "Material": "Recycled polyester", "Laptop size": "15.6 inch"}, 38,
     {"Quality": .85, "Design": .8, "Fit": .75, "Durability": .8, "Delivery": .6}),
    ("Slow Roast Filter Coffee", "Kaveri Hills", "Food and Beverages", 379, "Medium dark coffee and chicory blend.",
     {"Ingredients": "Coffee 80%, Chicory 20%", "Weight": "500 g"}, 57,
     {"Taste": .92, "Freshness": .75, "Packaging": .45, "Delivery": .6, "Value for Money": .8}),
    ("Plant Protein Chocolate", "Sprig", "Health and Wellness", 1299, "Pea and brown rice protein powder.",
     {"Protein": "24 g per serving", "Ingredients": "Pea protein, Brown rice protein, Cocoa", "Weight": "1 kg"}, 33,
     {"Taste": .4, "Effect": .7, "Packaging": .65, "Pricing": .3}),
    ("Quiet Spin Table Fan", "Aerion", "Home and Lifestyle", 2199, "Three speed table fan.",
     {"Sweep": "400 mm", "Power": "45 W"}, 29,
     {"Noise": .35, "Performance": .8, "Quality": .5, "Delivery": .45, "Customer Service": .4}),
    ("Anti-Dandruff Shampoo", "Varnika", "Personal Care", 325, "Sulphate-free shampoo with piroctone olamine.",
     {"Ingredients": "Piroctone Olamine, Tea Tree Oil", "Volume": "250 ml"}, 24,
     {"Performance": .7, "Fragrance": .75, "Skin Reaction": .5, "Packaging": .6}),
    ("Steel Insulated Bottle 1L", "Hillrun", "Home and Lifestyle", 749, "Double walled steel bottle.",
     {"Capacity": "1 L", "Material": "Stainless steel"}, 14, {"Quality": .85, "Packaging": .7, "Design": .8}),
    ("Ceramic Desk Lamp", "Loomleaf", "Home and Lifestyle", 1599, "Small lamp with a ceramic base.",
     {"Material": "Ceramic, Linen shade"}, 3, {"Design": .9, "Delivery": .5}),
]

PHRASES = {
    "Quality": (["the build quality is excellent", "it feels really well made", "good quality material"],
                ["the quality is poor", "the material feels cheap and flimsy", "quality was disappointing"]),
    "Pricing": (["the price is very affordable", "fairly priced for what you get"],
                ["it is overpriced", "the price is too expensive for this"]),
    "Value for Money": (["great value for money", "totally worth the money"],
                        ["not worth the money at all", "poor value for what I paid"]),
    "Packaging": (["the packaging was neat and secure", "it came nicely packed"],
                  ["the packaging was damaged", "the box arrived crushed", "the seal was broken and it leaked"]),
    "Delivery": (["delivery was quick and smooth", "it arrived early, happy with that"],
                 ["delivery was badly delayed", "it arrived late and dented"]),
    "Durability": (["it has lasted months and still feels sturdy", "very durable so far"],
                   ["it broke after two weeks", "it feels flimsy and cracked within a month"]),
    "Performance": (["it works really well", "I can see good results", "performance has been great"],
                    ["it stopped working properly", "I saw no results, very disappointing"]),
    "Design": (["the design looks lovely", "I love the colour and finish"],
               ["the finish looks dull and cheap", "the design is awkward"]),
    "Customer Service": (["customer support was helpful and quick"],
                         ["customer service was unhelpful", "the refund request was ignored, terrible support"]),
    "Skin Feel": (["the texture is lightweight and hydrating", "it absorbs nicely and my skin feels soft"],
                  ["it feels sticky and greasy", "the texture is heavy and annoying"]),
    "Skin Reaction": (["no irritation at all, very gentle and nice"], ["it gave me breakouts", "it caused itchy redness"]),
    "Fragrance": (["the smell is fresh and pleasant"], ["the smell is awful", "the fragrance is too strong and bad"]),
    "Battery": (["battery backup is excellent", "the battery easily lasts, very good"],
                ["the battery drains fast", "battery life is disappointing"]),
    "Sound": (["sound is crisp with good bass", "audio is clear and great"],
              ["the mic is bad on calls", "sound is muffled and poor"]),
    "Display": (["the display is bright and beautiful"], ["the screen is dull in sunlight, annoying"]),
    "Connectivity": (["bluetooth pairing is quick and easy"], ["bluetooth keeps disconnecting, frustrating"]),
    "Fit": (["the fit is comfortable", "it fits perfectly"], ["the size runs tight, bad fit", "the fit is too loose and odd"]),
    "Fabric": (["the fabric is soft and breathable"], ["the fabric faded after one wash", "it shrunk badly"]),
    "Taste": (["the taste is rich and wonderful", "I love the flavour"], ["the taste is bitter and unpleasant", "the flavour is bland and bad"]),
    "Freshness": (["it was fresh and aromatic"], ["it tasted stale"]),
    "Effect": (["I have good energy and digestion is fine, happy"], ["it left me bloated and uncomfortable"]),
    "Noise": (["it is very quiet, love that"], ["it is noisy and rattles"]),
}
OPENERS = ["", "", "Using it for a few weeks now. ", "Bought this last month. ", "Second time ordering. ",
           "Got it as a gift. ", "Ordered during a sale. "]
NEUTRAL = ["It is an ordinary product.", "Received the item today, will update after using it.",
           "It does what the listing says, nothing more to add.", "I have opened it and used it twice."]


def write_review(rng: random.Random, weights: dict, recent: bool, name: str) -> tuple[str, int]:
    if rng.random() < .06:
        return rng.choice(OPENERS) + rng.choice(NEUTRAL), 3
    picked = rng.sample(list(weights), k=min(rng.choice([1, 1, 1, 2, 2, 3]), len(weights)))
    parts, tones = [], []
    for aspect in picked:
        share = weights[aspect]
        # Two planted stories so the trend and alert screens have something to find.
        if recent and name.startswith("Niacinamide") and aspect == "Packaging":
            share = .08
        if recent and name.startswith("Pulse") and aspect == "Delivery":
            share = .95
        good = rng.random() < share
        tones.append(good)
        parts.append(rng.choice(PHRASES[aspect][0 if good else 1]))
    text = parts[0][0].upper() + parts[0][1:]
    for i, part in enumerate(parts[1:], start=1):
        text += (" but " if tones[i] != tones[i - 1] else " and ") + part
    praise = sum(tones) / len(tones)
    rating = rng.choice([4, 5, 5]) if praise == 1 else rng.choice([1, 2, 2]) if praise == 0 else rng.choice([3, 3, 4])
    return rng.choice(OPENERS) + text + ".", rating


def ensure_user(db, email, password, name, role):
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        user = User(email=email, name=name, password_hash=hash_password(password), role=role)
        db.add(user)
        db.flush()
        db.add(Admin(user_id=user.id) if role == "admin" else UserPreference(user_id=user.id))
    return user


def main(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(engine)
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    init_db()
    settings, rng, today = get_settings(), random.Random(42), date.today()

    with SessionLocal() as db:
        ensure_user(db, settings.demo_admin_email, settings.demo_admin_password, "Demo Admin", "admin")
        ensure_user(db, settings.demo_customer_email, settings.demo_customer_password, "Demo Customer", "customer")
        if db.scalar(select(func.count()).select_from(Product)):
            db.commit()
            print("Products already exist. Use --reset to start again.")
            return

        brands: dict[str, Brand] = {}
        total = 0
        for name, brand, category, price, description, specs, count, weights in PRODUCTS:
            product = Product(name=name, brand=brands.setdefault(brand, Brand(name=brand)), category=category,
                              price=price, description=description, is_synthetic=True,
                              view_count=rng.randint(5, 400))
            product.specs = [ProductSpecification(name=k, value=v, origin="demo") for k, v in specs.items()]
            db.add(product)
            db.flush()
            seen = set()
            for n in range(count):
                # More reviews in recent months, spread over about fifteen months.
                age = int(rng.triangular(0, 450, 0))
                body, rating = write_review(rng, weights, age < 60, name)
                if body in seen:
                    body = f"{body} Ordered in {(today - timedelta(days=age)):%B}, order {n + 1} for our home."
                seen.add(body)
                external = rng.random() < .3
                status = "pending" if age < 10 and rng.random() < .5 else "approved"
                review = Review(
                    product_id=product.id, source="external" if external else "platform",
                    source_name="Sample marketplace" if external else "REVIEWINTEL",
                    author_name=f"Sample shopper {rng.randint(100, 999)}", rating=rating, body=body,
                    original_date=None if external and rng.random() < .08 else today - timedelta(days=age),
                    status=status, verification="unverified", is_synthetic=True,
                    helpful_count=max(0, int(rng.gauss(1, 3))), fingerprint=fingerprint(body),
                    quality_rating=rng.choice([rating, rating, None]), value_rating=rng.choice([rating, None]),
                )
                if external:
                    review.external = ExternalReview(source_url="")
                db.add(review)
                analyse(db, review, product, check_similar=False)
                total += 1
            db.flush()

        # A copied review, so the moderation queue has a duplicate to look at.
        first = db.scalar(select(Review).order_by(Review.id))
        copied_review = False
        if first is not None:
            product = db.get(Product, first.product_id)
            if product is not None:
                copied_body = first.body + " Loved it"
                copy = Review(product_id=product.id, author_name="Sample shopper 007", rating=first.rating,
                              body=copied_body, original_date=today, status="flagged", is_synthetic=True,
                              fingerprint=fingerprint(copied_body))
                db.add(copy)
                db.flush()
                analyse(db, copy, product)
                copied_review = True

        db.commit()
        insights = regenerate(db)
        review_count = total + int(copied_review)
        print(f"Added {len(PRODUCTS)} products, {review_count} sample reviews and {insights} insights.")


if __name__ == "__main__":
    main("--reset" in sys.argv)
