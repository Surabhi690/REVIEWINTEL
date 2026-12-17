"""Database tables.

One `reviews` table holds every review, whatever its source. External reviews get an
extra row in `external_reviews` for provenance, so nothing is stored twice.
"""
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String,
                        Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Row:
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


def fk(target: str, **kw):
    return mapped_column(ForeignKey(target, ondelete="CASCADE"), index=True, **kw)


class User(Row, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(20), default="customer")
    avatar: Mapped[str] = mapped_column(String(120), default="", server_default="")
    # Raised when the password changes, which signs out older sessions.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class Admin(Row, Base):
    __tablename__ = "admins"
    user_id: Mapped[int] = fk("users.id", unique=True)
    title: Mapped[str] = mapped_column(String(80), default="Administrator")


class UserPreference(Row, Base):
    __tablename__ = "user_preferences"
    user_id: Mapped[int] = fk("users.id", unique=True)
    categories: Mapped[list] = mapped_column(JSON, default=list)


class SavedProduct(Row, Base):
    __tablename__ = "saved_products"
    __table_args__ = (UniqueConstraint("user_id", "product_id"),)
    user_id: Mapped[int] = fk("users.id")
    product_id: Mapped[int] = fk("products.id")


class ProductView(Row, Base):
    __tablename__ = "product_views"
    __table_args__ = (UniqueConstraint("user_id", "product_id"),)
    user_id: Mapped[int] = fk("users.id")
    product_id: Mapped[int] = fk("products.id")
    viewed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Brand(Row, Base):
    __tablename__ = "brands"
    name: Mapped[str] = mapped_column(String(120), unique=True)


class Product(Row, Base):
    __tablename__ = "products"
    name: Mapped[str] = mapped_column(String(300), index=True)
    brand_id: Mapped[int | None] = mapped_column(ForeignKey("brands.id"), index=True)
    category: Mapped[str] = mapped_column(String(60), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    image_url: Mapped[str] = mapped_column(String(1000), default="")
    variants: Mapped[list] = mapped_column(JSON, default=list)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0)

    brand: Mapped[Brand | None] = relationship(lazy="joined")
    specs: Mapped[list["ProductSpecification"]] = relationship(cascade="all, delete-orphan")
    sources: Mapped[list["ProductSource"]] = relationship(cascade="all, delete-orphan")


class ProductSpecification(Row, Base):
    __tablename__ = "product_specifications"
    product_id: Mapped[int] = fk("products.id")
    name: Mapped[str] = mapped_column(String(120))
    value: Mapped[str] = mapped_column(String(600))
    origin: Mapped[str] = mapped_column(String(30), default="page")  # page | user | demo


class ProductSource(Row, Base):
    __tablename__ = "product_sources"
    product_id: Mapped[int] = fk("products.id")
    url: Mapped[str] = mapped_column(String(1000))
    domain: Mapped[str] = mapped_column(String(200))
    method: Mapped[str] = mapped_column(String(30))  # page-metadata | link-only | manual


class Review(Row, Base):
    __tablename__ = "reviews"
    product_id: Mapped[int] = fk("products.id")
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    source: Mapped[str] = mapped_column(String(20), default="platform")  # platform | external
    source_name: Mapped[str] = mapped_column(String(120), default="REVIEWINTEL")
    author_name: Mapped[str] = mapped_column(String(120), default="Anonymous")
    rating: Mapped[int | None] = mapped_column(Integer)
    body: Mapped[str] = mapped_column(Text)
    pros: Mapped[str] = mapped_column(Text, default="")
    cons: Mapped[str] = mapped_column(Text, default="")
    quality_rating: Mapped[int | None] = mapped_column(Integer)
    value_rating: Mapped[int | None] = mapped_column(Integer)
    packaging_rating: Mapped[int | None] = mapped_column(Integer)
    performance_rating: Mapped[int | None] = mapped_column(Integer)
    original_date: Mapped[date | None] = mapped_column(Date, index=True)  # never guessed
    verification: Mapped[str] = mapped_column(String(20), default="unverified")  # unverified | claimed | verified
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    analysis_status: Mapped[str] = mapped_column(String(20), default="pending")
    helpful_count: Mapped[int] = mapped_column(Integer, default=0)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)

    sentiment: Mapped["ReviewSentiment | None"] = relationship(cascade="all, delete-orphan", lazy="selectin")
    analysis: Mapped["ReviewAnalysis | None"] = relationship(cascade="all, delete-orphan", lazy="selectin")
    aspects: Mapped[list["ReviewAspect"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    images: Mapped[list["ReviewImage"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    external: Mapped["ExternalReview | None"] = relationship(cascade="all, delete-orphan", lazy="selectin")


class ExternalReview(Row, Base):
    __tablename__ = "external_reviews"
    review_id: Mapped[int] = fk("reviews.id", unique=True)
    source_url: Mapped[str] = mapped_column(String(1000), default="")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ReviewImage(Row, Base):
    __tablename__ = "review_images"
    review_id: Mapped[int] = fk("reviews.id")
    filename: Mapped[str] = mapped_column(String(120))


class ReviewSentiment(Row, Base):
    __tablename__ = "review_sentiments"
    review_id: Mapped[int] = fk("reviews.id", unique=True)
    label: Mapped[str] = mapped_column(String(10), index=True)
    score: Mapped[float] = mapped_column(Float)  # -1 to 1
    confidence: Mapped[float | None] = mapped_column(Float)  # only when the model gives one
    model: Mapped[str] = mapped_column(String(160))


class ReviewAspect(Row, Base):
    __tablename__ = "review_aspects"
    review_id: Mapped[int] = fk("reviews.id")
    aspect: Mapped[str] = mapped_column(String(60), index=True)
    polarity: Mapped[str] = mapped_column(String(10))
    snippet: Mapped[str] = mapped_column(Text)


class ReviewAnalysis(Row, Base):
    __tablename__ = "review_analyses"
    review_id: Mapped[int] = fk("reviews.id", unique=True)
    key_phrases: Mapped[list] = mapped_column(JSON, default=list)
    statements: Mapped[dict] = mapped_column(JSON, default=dict)
    quality: Mapped[dict] = mapped_column(JSON, default=dict)
    flags: Mapped[list] = mapped_column(JSON, default=list)
    mentions: Mapped[list] = mapped_column(JSON, default=list)  # spec terms the review talks about


class ReviewReport(Row, Base):
    __tablename__ = "review_reports"
    __table_args__ = (UniqueConstraint("review_id", "user_id"),)
    review_id: Mapped[int] = fk("reviews.id")
    user_id: Mapped[int] = fk("users.id")
    reason: Mapped[str] = mapped_column(String(500))
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)


class HelpfulVote(Row, Base):
    __tablename__ = "helpful_votes"
    __table_args__ = (UniqueConstraint("review_id", "user_id"),)
    review_id: Mapped[int] = fk("reviews.id")
    user_id: Mapped[int] = fk("users.id")


class ModerationHistory(Row, Base):
    __tablename__ = "moderation_history"
    review_id: Mapped[int] = fk("reviews.id")
    admin_id: Mapped[int] = fk("users.id")
    from_status: Mapped[str] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(500), default="")


class AIInsight(Row, Base):
    __tablename__ = "ai_insights"
    product_id: Mapped[int] = fk("products.id")
    title: Mapped[str] = mapped_column(String(300))
    explanation: Mapped[str] = mapped_column(Text)
    metrics: Mapped[dict] = mapped_column(JSON)
    review_count: Mapped[int] = mapped_column(Integer)
    period: Mapped[str] = mapped_column(String(80))
    severity: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(Text)
    example_ids: Mapped[list] = mapped_column(JSON)


class ProductComparison(Row, Base):
    __tablename__ = "product_comparisons"
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    product_ids: Mapped[list] = mapped_column(JSON)
    summary: Mapped[str] = mapped_column(Text)


class Notification(Row, Base):
    __tablename__ = "notifications"
    user_id: Mapped[int] = fk("users.id")
    message: Mapped[str] = mapped_column(String(500))
    read: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLog(Row, Base):
    __tablename__ = "audit_logs"
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(80))
    detail: Mapped[str] = mapped_column(String(500), default="")


class AppSetting(Row, Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(60), unique=True)
    value: Mapped[dict] = mapped_column(JSON)
