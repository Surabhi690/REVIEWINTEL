import os
import sqlite3
import subprocess
import sys
from pathlib import Path

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
TEXT = "Used it daily for a month. The fit is comfortable but the delivery was badly delayed."


def register(client, email, password="first-password-1"):
    res = client.post("/api/auth/register", json={"name": "Asha Rao", "email": email, "password": password})
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_new_account_starts_empty(client):
    me = register(client, "new@example.com")
    data = client.get("/api/profile", headers=me).json()
    assert data["user"]["created_at"] and data["user"]["avatar_url"] == ""
    assert data["reviews"] == {"total": 0, "approved": 0, "pending": 0, "rejected": 0, "flagged": 0}
    assert data["saved"] == [] and data["recent"] == []
    assert client.get("/api/profile").status_code == 401


def test_editing_cannot_change_role_or_email(client):
    me = register(client, "edit@example.com")
    res = client.put("/api/profile", headers=me, json={"name": "Asha R", "role": "admin", "email": "x@y.com"})
    assert res.json()["name"] == "Asha R"
    assert res.json()["role"] == "customer" and res.json()["email"] == "edit@example.com"
    assert client.get("/api/admin/overview", headers=me).status_code == 403
    assert client.put("/api/profile", headers=me, json={"name": "   "}).status_code == 422


def test_profile_picture(client):
    me = register(client, "photo@example.com")
    bad = client.post("/api/profile/avatar", headers=me, files={"file": ("a.png", b"<svg/>", "image/png")})
    assert bad.status_code == 422
    url = client.post("/api/profile/avatar", headers=me,
                      files={"file": ("a.png", PNG, "image/png")}).json()["avatar_url"]
    assert client.get(url).content == PNG
    assert client.delete("/api/profile/avatar", headers=me).json()["avatar_url"] == ""
    assert client.get(url).status_code == 404


def test_password_change_signs_out_old_sessions(client):
    me = register(client, "pass@example.com")
    wrong = client.put("/api/profile/password", headers=me,
                       json={"current_password": "nope-nope", "new_password": "second-password-2"})
    assert wrong.status_code == 422
    res = client.put("/api/profile/password", headers=me,
                     json={"current_password": "first-password-1", "new_password": "second-password-2"})
    assert client.get("/api/profile", headers=me).status_code == 401
    assert client.get("/api/profile", headers={"Authorization": f"Bearer {res.json()['token']}"}).status_code == 200
    login = lambda pw: client.post("/api/auth/login", json={"email": "pass@example.com", "password": pw}).status_code
    assert login("first-password-1") == 401 and login("second-password-2") == 200


def test_saved_and_recently_viewed(client):
    me = register(client, "saved@example.com")
    for _ in range(2):
        client.put("/api/products/2/save", headers=me)
        client.post("/api/products/3/viewed", headers=me)
    client.post("/api/products/4/viewed", headers=me)
    data = client.get("/api/profile", headers=me).json()
    assert [p["id"] for p in data["saved"]] == [2]
    assert [p["id"] for p in data["recent"]] == [4, 3]
    client.delete("/api/products/2/save", headers=me)
    assert client.get("/api/auth/me", headers=me).json()["saved_ids"] == []


def test_review_lifecycle_as_the_author_sees_it(client, admin):
    me = register(client, "writer@example.com")
    assert client.get("/api/products/5/my-review", headers=me).json() is None
    blank = client.post("/api/products/5/reviews", headers=me, json={"rating": 4, "body": " " * 30})
    assert blank.status_code == 422
    review = client.post("/api/products/5/reviews", headers=me, json={"rating": 4, "body": TEXT}).json()
    mine = client.get("/api/me/reviews", headers=me).json()
    assert mine[0]["status"] == "pending" and mine[0]["product"]["name"] == "Everyday Cotton Kurta"
    assert client.get("/api/products/5/my-review", headers=me).json()["id"] == review["id"]

    client.post(f"/api/admin/reviews/{review['id']}/moderate", headers=admin,
                json={"status": "rejected", "reason": "Please describe the fit"})
    assert client.get("/api/me/reviews", headers=me).json()[0]["moderator_note"] == "Please describe the fit"
    assert client.get("/api/profile", headers=me).json()["reviews"]["rejected"] == 1
    assert client.get("/api/auth/me", headers=me).json()["notifications"][0]["read"] is False
    client.post("/api/profile/notifications/read", headers=me)
    assert client.get("/api/auth/me", headers=me).json()["notifications"][0]["read"] is True


def test_admin_can_edit_a_product(client, admin, customer):
    body = {"name": "Ceramic Desk Lamp", "brand": "Loomleaf", "category": "Home and Lifestyle", "price": 1499,
            "specs": [{"name": "Material", "value": "Ceramic, Linen shade"}, {"name": "Height", "value": "38 cm"}]}
    assert client.put("/api/admin/products/12", headers=customer, json=body).status_code == 403
    assert client.put("/api/admin/products/12", headers=admin, json=body).status_code == 200
    product = client.get("/api/products/12").json()
    assert product["price"] == 1499
    assert {s["name"]: s["origin"] for s in product["specs"]} == {"Material": "demo", "Height": "user"}
    attention = client.get("/api/admin/attention", headers=admin).json()
    assert attention["activity"] and attention["statuses"]["approved"] > 0
    assert client.get("/api/admin/attention", headers=customer).status_code == 403


def test_upgrading_keeps_existing_accounts_and_reviews(tmp_path):
    """Build a database as the first release left it, then apply the new migration."""
    root = Path(__file__).resolve().parent.parent
    database = tmp_path / "old.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{database.as_posix()}"}
    alembic = lambda rev: subprocess.run([sys.executable, "-m", "alembic", "upgrade", rev],
                                         cwd=root, env=env, check=True, capture_output=True)
    alembic("8157a7d52875")
    with sqlite3.connect(database) as db:
        db.execute("insert into users (id,email,name,password_hash,role,created_at) "
                   "values (1,'a@b.com','A','hash','customer','2026-01-01')")
        db.execute("insert into products (id,name,category,description,currency,image_url,variants,"
                   "is_synthetic,view_count,created_at) values (1,'P','Other','','INR','','[]',0,0,'2026-01-01')")
        db.execute("insert into reviews (id,product_id,user_id,source,source_name,author_name,body,pros,cons,"
                   "verification,status,analysis_status,helpful_count,is_synthetic,fingerprint,created_at) values "
                   "(1,1,1,'platform','R','A','kept','','','unverified','approved','done',0,0,'x','2026-01-01')")
    alembic("head")
    with sqlite3.connect(database) as db:
        assert db.execute("select email, avatar, token_version from users").fetchall() == [("a@b.com", "", 0)]
        assert db.execute("select body, user_id from reviews").fetchall() == [("kept", 1)]


def test_homepage_sections(client):
    home = client.get("/api/home")
    assert home.status_code == 200
    data = home.json()
    assert data["trending"] and data["recently_reviewed"][0]["last_review"]["body"]
    assert {h["kind"] for h in data["highlights"]} == {"positive", "negative"}
    assert all(h["count"] <= h["total"] for h in data["highlights"])
    assert sum(c["count"] for c in data["categories"]) == data["totals"]["products"]


def test_compare_lists_specifications(client):
    items = client.get("/api/compare?ids=1,3").json()["items"]
    assert len(items) == 2 and all("specs" in i for i in items)
