import os
import sys
import tempfile
from pathlib import Path

# A throwaway database, set before the app is imported.
folder = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{(folder / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(folder / "uploads")
os.environ["JWT_SECRET"] = "test-only-secret-not-for-real-use-0000"
os.environ["SENTIMENT_BACKEND"] = "lexicon"
os.environ["LLM_API_KEY"] = ""
os.environ["REVIEW_SOURCE_DOMAINS"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

import seed
from app import security
from app.config import get_settings
from app.main import app


@pytest.fixture(scope="session")
def client():
    seed.main()
    return TestClient(app)


@pytest.fixture(autouse=True)
def no_throttle():
    security._attempts.clear()


def sign_in(client, email, password):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.fixture(scope="session")
def admin(client):
    s = get_settings()
    return sign_in(client, s.demo_admin_email, s.demo_admin_password)


@pytest.fixture(scope="session")
def customer(client):
    s = get_settings()
    return sign_in(client, s.demo_customer_email, s.demo_customer_password)
