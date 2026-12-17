from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

CATEGORIES = [
    "Beauty and Skincare", "Fashion and Clothing", "Electronics", "Home and Lifestyle",
    "Food and Beverages", "Health and Wellness", "Personal Care", "Accessories", "Other",
]
Stars = int | None


def trimmed(low: int, high: int):
    """A required text field where spaces alone do not count."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=low, max_length=high)]


class Register(BaseModel):
    name: trimmed(2, 120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)


class Preferences(BaseModel):
    categories: list[str] = Field(default_factory=list, max_length=9)


class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)

    @field_validator("name")
    @classmethod
    def not_blank(cls, v):
        if len(v.strip()) < 2:
            raise ValueError("Enter your name")
        return v.strip()


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=72)
    new_password: str = Field(min_length=8, max_length=72)


class UrlIn(BaseModel):
    url: str = Field(min_length=8, max_length=1000)


class SpecIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    value: str = Field(min_length=1, max_length=600)


class ProductIn(BaseModel):
    name: trimmed(2, 300)
    brand: str = Field(default="", max_length=120)
    category: str
    description: str = Field(default="", max_length=5000)
    price: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=8)
    image_url: str = Field(default="", max_length=1000)
    url: str = Field(default="", max_length=1000)
    method: Literal["page-metadata", "link-only", "manual"] = "manual"
    specs: list[SpecIn] = Field(default_factory=list, max_length=40)
    variants: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("category")
    @classmethod
    def known_category(cls, v):
        if v not in CATEGORIES:
            raise ValueError("Unknown category")
        return v

    @field_validator("url", "image_url")
    @classmethod
    def web_links_only(cls, v):
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("Links must start with http:// or https://")
        return v


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    body: str = Field(min_length=15, max_length=5000)
    pros: str = Field(default="", max_length=600)
    cons: str = Field(default="", max_length=600)
    quality_rating: Stars = Field(default=None, ge=1, le=5)
    value_rating: Stars = Field(default=None, ge=1, le=5)
    packaging_rating: Stars = Field(default=None, ge=1, le=5)
    performance_rating: Stars = Field(default=None, ge=1, le=5)
    purchased: bool = False
    experienced_on: date | None = None

    @field_validator("body")
    @classmethod
    def real_text(cls, v):
        if len(v.strip()) < 15:
            raise ValueError("Write at least 15 characters about your experience")
        return v.strip()


class ReportIn(BaseModel):
    reason: trimmed(5, 500)


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=300)


class Moderate(BaseModel):
    status: Literal["pending", "approved", "rejected", "flagged"]
    reason: str = Field(default="", max_length=500)


class Thresholds(BaseModel):
    limited: int = Field(ge=2)
    emerging: int
    established: int
    large: int

    @field_validator("large")
    @classmethod
    def ascending(cls, v, info):
        d = info.data
        if not (d.get("limited", 0) < d.get("emerging", 0) < d.get("established", 0) < v):
            raise ValueError("Each threshold must be higher than the one before it")
        return v
