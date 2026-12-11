import httpx
import pytest
import respx

from app import scraper
from app.config import get_settings
from app.errors import AppError

from .conftest import fixture_html

URL = "https://example.com/article"
HTML = {"content-type": "text/html; charset=utf-8"}


async def run_scrape(url: str = URL):
    async with httpx.AsyncClient(follow_redirects=False) as client:
        return await scraper.scrape(url, client=client)


async def expect_error(code: str, status: int, url: str = URL) -> AppError:
    with pytest.raises(AppError) as exc:
        await run_scrape(url)
    assert exc.value.code == code
    assert exc.value.status == status
    return exc.value


# --------------------------------------------------------------------------
# Extraction (no network)
# --------------------------------------------------------------------------

class TestExtraction:
    def test_keeps_article_and_drops_page_chrome(self):
        title, text = scraper.extract_text(fixture_html("article.html"))
        assert "Tide pools are shallow pockets of seawater" in text
        assert "natural laboratories" in text
        for noise in (
            "TRACKING_SCRIPT_CONTENT",
            "NAVIGATION_LINK_TEXT",
            "SIDEBAR_AD_TEXT",
            "FOOTER_COPYRIGHT_TEXT",
            "color: red",
        ):
            assert noise not in text

    def test_fallback_drops_noise_when_trafilatura_finds_little(self, monkeypatch):
        monkeypatch.setattr(scraper.trafilatura, "extract", lambda *a, **k: None)
        _, text = scraper.extract_text(fixture_html("article.html"))
        assert "Tide pools are shallow pockets of seawater" in text
        assert "TRACKING_SCRIPT_CONTENT" not in text
        assert "FOOTER_COPYRIGHT_TEXT" not in text

    def test_title_prefers_og_title(self):
        title, _ = scraper.extract_text(fixture_html("article.html"))
        assert title == "How Tide Pools Work"

    def test_title_falls_back_to_title_tag_then_h1(self):
        assert scraper.extract_text("<title> Plain  Title </title><p>x</p>")[0] == "Plain Title"
        assert scraper.extract_text("<body><h1>Heading Only</h1></body>")[0] == "Heading Only"
        assert scraper.extract_text("<body><p>no title</p></body>")[0] == ""

    def test_normalize_whitespace(self):
        assert scraper.normalize_whitespace("  a   b \n\n\n\n c\t d ") == "a b\n\nc d"


class TestTruncate:
    def test_short_text_untouched(self):
        assert scraper.truncate("hello", 100) == ("hello", False)

    def test_cuts_at_paragraph_boundary(self):
        text = "a" * 90 + "\n\n" + "b" * 50
        cut, truncated = scraper.truncate(text, 100)
        assert truncated
        assert cut == "a" * 90

    def test_hard_cut_when_no_nearby_boundary(self):
        cut, truncated = scraper.truncate("x" * 500, 100)
        assert truncated
        assert len(cut) == 100


# --------------------------------------------------------------------------
# Fetching (HTTP mocked with respx, DNS faked in conftest)
# --------------------------------------------------------------------------

@respx.mock
async def test_scrape_happy_path():
    respx.get(URL).respond(200, headers=HTML, text=fixture_html("article.html"))
    page = await run_scrape()
    assert page.final_url == URL
    assert page.page_title == "How Tide Pools Work"
    assert page.word_count >= 50
    assert page.truncated is False
    assert "natural laboratories" in page.text


@respx.mock
async def test_follows_redirect_and_reports_final_url():
    respx.get(URL).respond(301, headers={"location": "/moved"})
    respx.get("https://example.com/moved").respond(
        200, headers=HTML, text=fixture_html("article.html")
    )
    page = await run_scrape()
    assert page.final_url == "https://example.com/moved"


@respx.mock
async def test_redirect_to_private_address_is_blocked():
    respx.get(URL).respond(302, headers={"location": "http://169.254.169.254/latest"})
    metadata = respx.get("http://169.254.169.254/latest").respond(200, text="secret")
    await expect_error("BLOCKED_URL", 400)
    assert not metadata.called


@respx.mock
async def test_too_many_redirects():
    respx.get(URL).respond(302, headers={"location": URL})
    await expect_error("FETCH_FAILED", 502)


@respx.mock
@pytest.mark.parametrize(
    ("status", "fragment"),
    [(404, "404"), (403, "blocked"), (429, "blocked"), (500, "500")],
)
async def test_http_error_status(status, fragment):
    respx.get(URL).respond(status, headers=HTML, text="nope")
    err = await expect_error("FETCH_FAILED", 502)
    assert fragment in err.message


@respx.mock
@pytest.mark.parametrize(
    "content_type", ["application/pdf", "image/png", "application/json"]
)
async def test_non_html_rejected(content_type):
    respx.get(URL).respond(200, headers={"content-type": content_type}, content=b"%PDF")
    await expect_error("UNSUPPORTED_CONTENT", 415)


@respx.mock
async def test_missing_content_type_is_accepted():
    respx.get(URL).respond(200, content=fixture_html("article.html").encode())
    page = await run_scrape()
    assert "natural laboratories" in page.text


@respx.mock
async def test_declared_oversized_body_rejected():
    big = str(get_settings().max_page_bytes + 1)
    respx.get(URL).respond(200, headers={**HTML, "content-length": big}, content=b"")
    await expect_error("PAGE_TOO_LARGE", 413)


@respx.mock
async def test_streamed_oversized_body_rejected(monkeypatch):
    monkeypatch.setattr(get_settings(), "max_page_bytes", 1000)

    async def stream():
        for _ in range(5):
            yield b"x" * 400

    respx.get(URL).respond(200, headers=HTML, stream=stream())
    await expect_error("PAGE_TOO_LARGE", 413)


@respx.mock
@pytest.mark.parametrize(
    "body",
    [
        "<p>This domain is for use in documentation examples.</p>",
        "<p>Hello</p>",
    ],
)
async def test_short_page_is_still_scraped(body):
    html = f"<html><head><title>Short</title></head><body>{body}</body></html>"
    respx.get(URL).respond(200, headers=HTML, text=html)
    page = await run_scrape()
    assert page.page_title == "Short"
    assert page.word_count >= 1
    assert page.text in body


@respx.mock
async def test_page_with_only_markup_has_no_content():
    html = "<html><head><title>Blank</title></head><body><div></div></body></html>"
    respx.get(URL).respond(200, headers=HTML, text=html)
    await expect_error("NO_CONTENT", 422)


@respx.mock
async def test_javascript_only_page_has_no_content():
    respx.get(URL).respond(200, headers=HTML, text=fixture_html("empty_app.html"))
    await expect_error("NO_CONTENT", 422)


@respx.mock
async def test_long_page_is_truncated(monkeypatch):
    monkeypatch.setattr(get_settings(), "max_content_chars", 300)
    respx.get(URL).respond(200, headers=HTML, text=fixture_html("article.html"))
    page = await run_scrape()
    assert page.truncated is True
    assert len(page.text) <= 300


@respx.mock
async def test_timeout():
    respx.get(URL).mock(side_effect=httpx.ReadTimeout("slow"))
    await expect_error("FETCH_TIMEOUT", 504)


@respx.mock
async def test_connection_error():
    respx.get(URL).mock(side_effect=httpx.ConnectError("refused"))
    await expect_error("FETCH_FAILED", 502)


@respx.mock
async def test_decodes_meta_charset_when_header_has_none():
    html = (
        '<html><head><meta charset="iso-8859-1"><title>Caf\xe9</title></head>'
        "<body><article><p>"
        + "Le caf\xe9 est tr\xe8s bon et la cr\xe8me br\xfbl\xe9e aussi. " * 12
        + "</p></article></body></html>"
    )
    respx.get(URL).respond(
        200, headers={"content-type": "text/html"}, content=html.encode("iso-8859-1")
    )
    page = await run_scrape()
    assert page.page_title == "Café"
    assert "crème brûlée" in page.text
