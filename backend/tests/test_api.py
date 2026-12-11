import pytest
from fastapi.testclient import TestClient

from app import errors, main, rate_limit, scraper, summarizer
from app.rate_limit import RateLimiter
from app.schemas import PageSummary
from app.scraper import ScrapedPage

PAGE = ScrapedPage(
    final_url="https://example.com/final",
    page_title="Example Page",
    text="Some page text " * 20,
    word_count=60,
    truncated=True,
)
SUMMARY = PageSummary(title="Example", tldr="An example page.", key_points=["a", "b", "c"])


@pytest.fixture
def client():
    return TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def stubs(monkeypatch):
    """Stub the scraper and Claude; give each test a fresh, generous limiter."""
    calls = {"scrape": [], "summarize": 0}

    async def fake_scrape(url, client=None):
        calls["scrape"].append(url)
        return PAGE

    async def fake_summarize(page):
        calls["summarize"] += 1
        return summarizer.SummaryResult(
            summary=SUMMARY, model="claude-haiku-5-5",
            input_tokens=100, output_tokens=20, request_id="req_1",
        )

    monkeypatch.setattr(scraper, "scrape", fake_scrape)
    monkeypatch.setattr(summarizer, "summarize", fake_summarize)
    monkeypatch.setattr(rate_limit, "_limiter", RateLimiter(per_minute=100, per_day=100))
    return calls


def assert_error(response, code, status):
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_summarize_happy_path(client, stubs):
    response = client.post("/api/summarize", json={"url": "example.com/page"})
    assert response.status_code == 200
    assert response.json() == {
        "url": "https://example.com/page",
        "final_url": "https://example.com/final",
        "summary": {"title": "Example", "tldr": "An example page.", "key_points": ["a", "b", "c"]},
        "meta": {
            "page_title": "Example Page",
            "word_count": 60,
            "truncated": True,
            "model": "claude-haiku-5-5",
        },
    }
    # The scraper receives the normalized URL.
    assert stubs["scrape"] == ["https://example.com/page"]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"url": 123},
        {"url": None},
        {"link": "https://example.com"},
        {"url": "https://example.com/" + "a" * 3000},
        {"url": ""},
        {"url": "ftp://example.com"},
    ],
)
def test_invalid_input_maps_to_invalid_url(client, stubs, payload):
    assert_error(client.post("/api/summarize", json=payload), "INVALID_URL", 400)
    assert stubs["scrape"] == []


def test_non_json_body_is_invalid_url(client):
    response = client.post(
        "/api/summarize", content="not json", headers={"content-type": "application/json"}
    )
    assert_error(response, "INVALID_URL", 400)


@pytest.mark.parametrize(
    "error",
    [
        errors.blocked_url(),
        errors.fetch_failed(),
        errors.fetch_timeout(),
        errors.unsupported_content(),
        errors.page_too_large(),
        errors.no_content(),
    ],
)
def test_scraper_errors_are_returned(client, monkeypatch, error):
    async def failing_scrape(url, client=None):
        raise error

    monkeypatch.setattr(scraper, "scrape", failing_scrape)
    assert_error(client.post("/api/summarize", json={"url": "https://example.com"}), error.code, error.status)


@pytest.mark.parametrize(
    "error", [errors.ai_refused(), errors.ai_unavailable(), errors.internal_error()]
)
def test_summarizer_errors_are_returned(client, monkeypatch, error):
    async def failing_summarize(page):
        raise error

    monkeypatch.setattr(summarizer, "summarize", failing_summarize)
    assert_error(client.post("/api/summarize", json={"url": "https://example.com"}), error.code, error.status)


def test_unexpected_exception_is_internal_error_without_details(client, monkeypatch):
    async def broken(url, client=None):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(scraper, "scrape", broken)
    response = client.post("/api/summarize", json={"url": "https://example.com"})
    assert_error(response, "INTERNAL_ERROR", 500)
    assert "secret" not in response.text


def test_rate_limit_returns_429_with_retry_after(client, monkeypatch, stubs):
    monkeypatch.setattr(rate_limit, "_limiter", RateLimiter(per_minute=2, per_day=10))
    for _ in range(2):
        assert client.post("/api/summarize", json={"url": "https://example.com"}).status_code == 200
    response = client.post("/api/summarize", json={"url": "https://example.com"})
    assert_error(response, "RATE_LIMITED", 429)
    assert 1 <= int(response.headers["retry-after"]) <= 60
    assert stubs["summarize"] == 2


def test_invalid_urls_do_not_use_up_the_rate_limit(client, monkeypatch):
    monkeypatch.setattr(rate_limit, "_limiter", RateLimiter(per_minute=1, per_day=10))
    for _ in range(3):
        client.post("/api/summarize", json={"url": "ftp://nope"})
    assert client.post("/api/summarize", json={"url": "https://example.com"}).status_code == 200


def test_rate_limit_is_per_client_ip(client, monkeypatch):
    monkeypatch.setattr(rate_limit, "_limiter", RateLimiter(per_minute=1, per_day=10))
    url = {"url": "https://example.com"}
    assert client.post("/api/summarize", json=url, headers={"x-forwarded-for": "1.1.1.1"}).status_code == 200
    assert client.post("/api/summarize", json=url, headers={"x-forwarded-for": "1.1.1.1"}).status_code == 429
    assert client.post("/api/summarize", json=url, headers={"x-forwarded-for": "2.2.2.2, 10.0.0.1"}).status_code == 200


class TestRateLimiter:
    def test_minute_window_frees_up(self):
        now = [1000.0]
        limiter = RateLimiter(per_minute=2, per_day=100, clock=lambda: now[0])
        limiter.check("ip")
        limiter.check("ip")
        with pytest.raises(errors.AppError) as exc:
            limiter.check("ip")
        assert exc.value.headers["Retry-After"] == "60"
        now[0] += 61
        limiter.check("ip")  # allowed again

    def test_day_window(self):
        now = [0.0]
        limiter = RateLimiter(per_minute=100, per_day=3, clock=lambda: now[0])
        for _ in range(3):
            limiter.check("ip")
            now[0] += 120
        with pytest.raises(errors.AppError) as exc:
            limiter.check("ip")
        assert exc.value.code == "RATE_LIMITED"
        assert int(exc.value.headers["Retry-After"]) > 60
        now[0] += 24 * 60 * 60
        limiter.check("ip")
