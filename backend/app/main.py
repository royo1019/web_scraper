import logging
import time
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import errors, scraper, summarizer
from .errors import AppError
from .rate_limit import client_ip, get_limiter
from .schemas import SummarizeRequest, SummarizeResponse, SummaryMeta
from .url_guard import normalize_url

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")

app = FastAPI(title="Page Summarizer API")


# --------------------------------------------------------------------------
# Error handling: every error uses {"error": {"code", "message"}}
# --------------------------------------------------------------------------

def error_response(err: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=err.status,
        content={"error": {"code": err.code, "message": err.message}},
        headers=err.headers,
    )


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return error_response(exc)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(errors.invalid_url())


@app.exception_handler(Exception)
async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled error on %s", request.url.path)
    return error_response(errors.internal_error())


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------

@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/summarize", response_model=SummarizeResponse)
async def summarize(body: SummarizeRequest, request: Request) -> SummarizeResponse:
    started = time.perf_counter()
    host = "-"
    outcome = "ok"
    fetch_ms = ai_ms = 0
    tokens = "-"
    request_id = None
    try:
        url = normalize_url(body.url)
        host = urlsplit(url).hostname or "-"
        # Invalid URLs are rejected above without using up the user's quota.
        get_limiter().check(client_ip(request))

        t0 = time.perf_counter()
        page = await scraper.scrape(url)
        fetch_ms = round((time.perf_counter() - t0) * 1000)

        t1 = time.perf_counter()
        result = await summarizer.summarize(page)
        ai_ms = round((time.perf_counter() - t1) * 1000)
        tokens = f"{result.input_tokens}/{result.output_tokens}"
        request_id = result.request_id

        return SummarizeResponse(
            url=url,
            final_url=page.final_url,
            summary=result.summary,
            meta=SummaryMeta(
                page_title=page.page_title,
                word_count=page.word_count,
                truncated=page.truncated,
                model=result.model,
            ),
        )
    except AppError as err:
        outcome = err.code
        raise
    except Exception:
        outcome = "INTERNAL_ERROR"
        raise
    finally:
        # One line per request: no page text, no keys.
        log.info(
            "summarize host=%s outcome=%s fetch_ms=%s ai_ms=%s total_ms=%s tokens_in_out=%s request_id=%s",
            host, outcome, fetch_ms, ai_ms,
            round((time.perf_counter() - started) * 1000), tokens, request_id,
        )
