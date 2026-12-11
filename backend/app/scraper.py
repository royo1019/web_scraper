"""Fetch a web page safely and extract its main readable text."""

import asyncio
import re
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx
import trafilatura
from bs4 import BeautifulSoup

from . import errors
from .config import get_settings
from .url_guard import check_url

# An honest, descriptive User-Agent. Sites such as Wikipedia reject
# browser-like strings that carry an extra bot tag.
USER_AGENT = "PageSummarizer/1.0 (+https://github.com/royo1019/web_scraper)"
HTML_TYPES = ("text/html", "application/xhtml+xml")
REDIRECT_CODES = (301, 302, 303, 307, 308)
NON_CONTENT_TAGS = ("script", "style", "noscript", "template")
NOISE_TAGS = ("script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "iframe", "template")
META_CHARSET = re.compile(rb"""<meta[^>]+charset=["']?\s*([A-Za-z0-9_.:-]+)""", re.IGNORECASE)


@dataclass
class FetchedPage:
    final_url: str
    html: str


@dataclass
class ScrapedPage:
    final_url: str
    page_title: str
    text: str
    word_count: int
    truncated: bool


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------

async def fetch_html(url: str, client: httpx.AsyncClient | None = None) -> FetchedPage:
    """Fetch a URL, following redirects manually so each hop is SSRF-checked."""
    settings = get_settings()
    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(
            follow_redirects=False,
            timeout=httpx.Timeout(settings.fetch_timeout_seconds, connect=5.0),
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                "Accept-Language": "en-US,en;q=0.8",
            },
        )
    try:
        # Overall deadline for DNS checks, redirects and the body download.
        async with asyncio.timeout(settings.fetch_timeout_seconds):
            return await _fetch_following_redirects(client, url)
    except TimeoutError:
        raise errors.fetch_timeout() from None
    except httpx.TimeoutException:
        raise errors.fetch_timeout() from None
    except httpx.HTTPError:
        raise errors.fetch_failed("Couldn't connect to that website.") from None
    finally:
        if owns_client:
            await client.aclose()


async def _fetch_following_redirects(client: httpx.AsyncClient, url: str) -> FetchedPage:
    settings = get_settings()
    for _ in range(settings.max_redirects + 1):
        await check_url(url)
        async with client.stream("GET", url) as response:
            if response.status_code in REDIRECT_CODES and "location" in response.headers:
                url = urljoin(url, response.headers["location"])
                continue
            if response.status_code >= 400:
                raise errors.fetch_failed(_status_message(response.status_code))
            _check_content_type(response)
            body = await _read_capped(response, settings.max_page_bytes)
            return FetchedPage(final_url=url, html=_decode(body, response.charset_encoding))
    raise errors.fetch_failed("The page redirected too many times.")


def _status_message(status: int) -> str:
    if status in (401, 403, 429):
        return f"The site blocked our request (it returned {status}). Try a different page."
    if status == 404:
        return "Couldn't load the page (site returned 404 — page not found)."
    return f"Couldn't load the page (site returned {status})."


def _check_content_type(response: httpx.Response) -> None:
    content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
    # A missing Content-Type is allowed: many small servers omit it.
    if content_type and content_type not in HTML_TYPES:
        raise errors.unsupported_content()


async def _read_capped(response: httpx.Response, limit: int) -> bytes:
    declared = response.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise errors.page_too_large()
    chunks: list[bytes] = []
    size = 0
    async for chunk in response.aiter_bytes():
        size += len(chunk)
        if size > limit:
            raise errors.page_too_large()
        chunks.append(chunk)
    return b"".join(chunks)


def _decode(body: bytes, header_charset: str | None) -> str:
    """Decode using the header charset, then a <meta> charset, then utf-8."""
    candidates = [header_charset]
    match = META_CHARSET.search(body[:4096])
    if match:
        candidates.append(match.group(1).decode("ascii", "ignore"))
    for charset in candidates:
        if not charset:
            continue
        try:
            return body.decode(charset)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------

def extract_title(soup: BeautifulSoup) -> str:
    og = soup.find("meta", attrs={"property": "og:title"})
    if og and og.get("content", "").strip():
        return _clean_line(og["content"])
    if soup.title and soup.title.get_text(strip=True):
        return _clean_line(soup.title.get_text())
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        return _clean_line(h1.get_text())
    return ""


def extract_text(html: str, url: str | None = None) -> tuple[str, str]:
    """Return (title, main text). trafilatura first, BeautifulSoup as fallback."""
    soup = BeautifulSoup(html, "lxml")
    title = extract_title(soup)

    # Never treat code or "please enable JavaScript" notices as page content.
    for tag in soup(NON_CONTENT_TAGS):
        tag.decompose()

    main_text = trafilatura.extract(
        str(soup), url=url, include_comments=False, include_tables=True
    ) or ""
    main_text = normalize_whitespace(main_text)

    if count_words(main_text) < get_settings().fallback_threshold_words:
        fallback = normalize_whitespace(_fallback_text(soup))
        if count_words(fallback) > count_words(main_text):
            main_text = fallback

    return title, main_text


def _fallback_text(soup: BeautifulSoup) -> str:
    for tag in soup(NOISE_TAGS):
        tag.decompose()
    root = soup.find("article") or soup.find("main") or soup.body or soup
    return root.get_text(separator="\n")


def _clean_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_whitespace(text: str) -> str:
    lines = [_clean_line(line) for line in text.splitlines()]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def count_words(text: str) -> int:
    return len(text.split())


def truncate(text: str, max_chars: int) -> tuple[str, bool]:
    """Cut text to max_chars, preferring a paragraph or line boundary."""
    if len(text) <= max_chars:
        return text, False
    cut = text[:max_chars]
    boundary = max(cut.rfind("\n\n"), cut.rfind("\n"))
    if boundary >= max_chars * 0.8:
        cut = cut[:boundary]
    return cut.rstrip(), True


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------

async def scrape(url: str, client: httpx.AsyncClient | None = None) -> ScrapedPage:
    settings = get_settings()
    page = await fetch_html(url, client=client)
    title, text = extract_text(page.html, page.final_url)

    word_count = count_words(text)
    if word_count < settings.min_words:
        raise errors.no_content()

    text, truncated = truncate(text, settings.max_content_chars)
    return ScrapedPage(
        final_url=page.final_url,
        page_title=title,
        text=text,
        word_count=word_count,
        truncated=truncated,
    )
