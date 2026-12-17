import pytest

from app.ai import aspects, sentiment, text
from app.services import extraction


@pytest.mark.parametrize("review,label", [
    ("The sound is crisp and I love it.", "positive"),
    ("It broke after two weeks. Very disappointing.", "negative"),
    ("The texture is lightweight and hydrating but the pump leaked.", "mixed"),
    ("I received the parcel on Tuesday.", "neutral"),
    ("The quality is not good at all.", "negative"),
    ("Battery is excellent but bluetooth keeps disconnecting.", "mixed"),
    ("Not worth the money at all.", "negative"),
    ("It stopped working properly.", "negative"),
])
def test_sentiment(review, label):
    assert sentiment.classify(review)["label"] == label


def test_no_made_up_confidence():
    assert sentiment.classify("Great product")["confidence"] is None


def test_aspects_follow_their_own_clause():
    result = sentiment.classify("Battery backup is excellent but the delivery was badly delayed")
    found = {a["aspect"]: a["polarity"] for a in aspects.extract(result["scored"], "Electronics")}
    assert found["Battery"] == "positive"
    assert found["Delivery"] == "negative"


def test_near_copies_are_spotted():
    other, score = text.nearest("The box arrived crushed and leaking", [(1, "The box arrived crushed and leaking!"),
                                                                       (2, "Lovely coffee")])
    assert other == 1 and score > 0.9


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://localhost/a", "http://169.254.169.254/latest",
                                 "http://10.0.0.5/x", "file:///etc/passwd", "http://[::1]/"])
def test_private_addresses_refused(url):
    with pytest.raises(extraction.ExtractionError):
        extraction.check_public_url(url)


def test_marketplaces_are_not_fetched(monkeypatch):
    monkeypatch.setattr(extraction, "_fetch", lambda u: pytest.fail("should not request a marketplace"))
    result = extraction.preview("https://www.amazon.in/Varnika-Niacinamide-Face-Serum/dp/B000000000")
    assert result["method"] == "link-only"
    assert result["name"] == "Varnika Niacinamide Face Serum"
    assert result["price"] is None and result["specs"] == []


def test_product_markup_is_parsed():
    html = """<script type="application/ld+json">{"@type":"Product","name":"Demo Lamp","brand":{"name":"Acme"},
    "offers":{"price":"1,299","priceCurrency":"INR"},"material":"Ceramic",
    "review":[{"@type":"Review","reviewBody":"Lovely soft light","author":{"name":"A"},
    "reviewRating":{"ratingValue":"5"}}]}</script>"""
    fields, reviews = extraction.parse_html(html, "https://shop.example/p")
    assert fields["name"] == "Demo Lamp" and fields["brand"] == "Acme" and fields["price"] == 1299
    assert reviews[0]["rating"] == 5 and reviews[0]["date"] is None  # no date given, none invented


def test_transformer_scores_are_mapped(monkeypatch):
    fake = lambda texts, **kwargs: [[{"label": "negative", "score": 0.1}, {"label": "neutral", "score": 0.1},
                           {"label": "positive", "score": 0.8}]]
    monkeypatch.setattr(sentiment.get_settings(), "sentiment_backend", "transformer")
    monkeypatch.setattr(sentiment, "_pipeline", lambda: fake)
    result = sentiment.classify("Lovely")
    assert result["label"] == "positive" and result["confidence"] == 0.8


@pytest.mark.parametrize("reply,kept", [("Praised for sound [#1].", True), ("Great [#99].", False), ("Great.", False)])
def test_language_model_must_cite_what_it_was_given(monkeypatch, reply, kept):
    from app.ai import llm

    class Response:
        raise_for_status = lambda self: None
        json = lambda self: {"choices": [{"message": {"content": reply}}]}

    monkeypatch.setattr(llm.get_settings(), "llm_api_key", "test")
    monkeypatch.setattr(llm.get_settings(), "llm_model", "test")
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: Response())
    assert (llm.ask("q", [(1, "Sound is good")]) is not None) == kept


def test_failed_language_model_is_not_credited(monkeypatch):
    from app.ai import llm, verdict
    from app.models import Review

    monkeypatch.setattr(llm.get_settings(), "llm_api_key", "test")
    monkeypatch.setattr(llm.get_settings(), "llm_model", "test")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: None)
    reviews = [Review(id=i, body=b, is_synthetic=False, source="platform") for i, b in
               ((1, "The pump leaked in the box"), (2, "Lovely soft texture"))]
    assert verdict.answer("Does the pump leak?", reviews)["written_by"] == "retrieval only"


def test_redirected_robots_rules_are_still_obeyed(monkeypatch):
    import httpx

    def site(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(301, headers={"location": "/rules.txt"})
        if request.url.path == "/rules.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private")
        pytest.fail("the page itself must not be requested")

    real = httpx.Client
    monkeypatch.setattr(extraction, "check_public_url", lambda u: u)
    monkeypatch.setattr(extraction.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(site), **kw))
    with pytest.raises(extraction.ExtractionError, match="asks automated tools"):
        extraction._fetch("https://shop.example/private/item")
