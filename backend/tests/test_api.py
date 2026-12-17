import io
from pathlib import Path

ADMIN_ROUTES = ["/api/admin/overview", "/api/admin/reviews", "/api/admin/export/reviews.csv", "/api/admin/audit"]


def test_admin_routes_are_closed(client, customer):
    for route in ADMIN_ROUTES:
        assert client.get(route).status_code == 401, route
        assert client.get(route, headers=customer).status_code == 403, route


def test_registration_cannot_choose_a_role(client):
    res = client.post("/api/auth/register", json={
        "name": "Test Person", "email": "t@example.com", "password": "long-enough-1", "role": "admin"})
    assert res.json()["user"]["role"] == "customer"


def test_counts_add_up(client, admin):
    stats = client.get("/api/admin/overview", headers=admin).json()["stats"]
    assert stats["total"] >= 500
    assert sum(stats[k] for k in ("positive", "negative", "neutral", "mixed")) == stats["total"]


def test_review_goes_through_moderation(client, customer, admin):
    product = client.get("/api/products").json()[0]["id"]
    before = client.get(f"/api/products/{product}").json()["stats"]["total"]
    res = client.post(f"/api/products/{product}/reviews", headers=customer, json={
        "rating": 3, "body": "The sound is crisp and clear but the delivery was badly delayed.", "purchased": True})
    assert res.status_code == 201
    review = res.json()
    assert review["sentiment"]["label"] == "mixed" and review["status"] == "pending"
    assert review["verification"] == "claimed"
    assert client.get(f"/api/products/{product}").json()["stats"]["total"] == before

    url = f"/api/admin/reviews/{review['id']}"
    assert client.post(f"{url}/moderate", headers=admin, json={"status": "rejected"}).status_code == 422
    assert client.post(f"{url}/moderate", headers=admin, json={"status": "approved"}).status_code == 200
    assert client.get(f"/api/products/{product}").json()["stats"]["total"] == before + 1
    assert client.get(f"{url}/history", headers=admin).json()[0]["to"] == "approved"

    again = client.post(f"/api/products/{product}/reviews", headers=customer,
                        json={"rating": 5, "body": "Trying to review the same thing twice."})
    assert again.status_code == 409

    photo = client.post(f"/api/reviews/{review['id']}/images", headers=customer,
                        files={"file": ("a.png", b"<script>not a picture</script>", "image/png")})
    assert photo.status_code == 422


def test_thin_evidence_gives_no_verdict(client):
    lamp = next(p for p in client.get("/api/products?q=lamp").json() if "Lamp" in p["name"])
    verdict = client.get(f"/api/products/{lamp['id']}").json()["verdict"]
    assert verdict["evidence"] == "Insufficient evidence" and verdict["loved"] == []


def test_explorer_filters(client):
    product = client.get("/api/products").json()[0]["id"]
    items = client.get(f"/api/products/{product}/reviews?sentiment=negative&size=50").json()["items"]
    assert items and all(i["sentiment"]["label"] == "negative" for i in items)
    assert not any("analysis" in i for i in items)  # moderation flags stay private
    dates = [i["date"] for i in items if i["date"]]
    assert dates == sorted(dates, reverse=True)


def test_compare_ask_timeline_insights(client, admin):
    ids = [p["id"] for p in client.get("/api/products").json()[:2]]
    assert client.get(f"/api/compare?ids={ids[0]},{ids[1]}").json()["summary"]
    assert client.get(f"/api/compare?ids={ids[0]}").status_code == 422
    assert client.post(f"/api/products/{ids[0]}/ask", json={"question": "How is the battery?"}).status_code == 200
    assert client.get("/api/admin/timeline", headers=admin).json()["current"]["total"] > 0
    insights = client.get("/api/admin/insights", headers=admin).json()
    assert insights and all(i["review_count"] and i["examples"] and i["action"] for i in insights)


def test_import_skips_loose_matches_and_duplicates(client, admin):
    data = (Path(__file__).resolve().parent.parent / "data" / "sample_reviews.csv").read_bytes()
    send = lambda: client.post("/api/admin/import", headers=admin,
                               files={"file": ("sample.csv", io.BytesIO(data), "text/csv")}).json()
    first = send()
    assert first["added"] == 3 and first["skipped"] == 1
    assert send()["duplicates"] == 3


def test_exports(client, admin):
    for kind in ["products", "sentiment", "reviews", "insights", "monthly", "negative", "positive"]:
        assert client.get(f"/api/admin/export/{kind}.csv", headers=admin).status_code == 200
        assert client.get(f"/api/admin/export/{kind}.pdf", headers=admin).content[:4] == b"%PDF"


def test_thresholds(client, admin):
    bad = {"limited": 10, "emerging": 5, "established": 50, "large": 100}
    assert client.put("/api/admin/thresholds", headers=admin, json=bad).status_code == 422
    good = {"limited": 5, "emerging": 20, "established": 50, "large": 100}
    assert client.put("/api/admin/thresholds", headers=admin, json=good).status_code == 200


def test_blank_name_is_refused(client):
    res = client.post("/api/auth/register",
                      json={"name": "    ", "email": "blank@example.com", "password": "long-enough-1"})
    assert res.status_code == 422
