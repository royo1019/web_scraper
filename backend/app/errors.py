"""Application errors that map to the JSON error contract in SPEC.md section 3."""


class AppError(Exception):
    """An error with a stable code, an HTTP status and a user-facing message."""

    def __init__(
        self,
        code: str,
        status: int,
        message: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message
        self.headers = headers or {}


def invalid_url(message: str = "That doesn't look like a valid web address.") -> AppError:
    return AppError("INVALID_URL", 400, message)


def blocked_url() -> AppError:
    return AppError("BLOCKED_URL", 400, "That address can't be fetched.")


def fetch_failed(message: str = "Couldn't load the page.") -> AppError:
    return AppError("FETCH_FAILED", 502, message)


def fetch_timeout() -> AppError:
    return AppError("FETCH_TIMEOUT", 504, "The page took too long to respond.")


def unsupported_content() -> AppError:
    return AppError(
        "UNSUPPORTED_CONTENT",
        415,
        "This link isn't a web page we can read (e.g. PDF or image).",
    )


def page_too_large() -> AppError:
    return AppError("PAGE_TOO_LARGE", 413, "This page is too large to process.")


def no_content() -> AppError:
    return AppError(
        "NO_CONTENT",
        422,
        "Couldn't find readable text — this site may need JavaScript.",
    )


def rate_limited(retry_after: int) -> AppError:
    return AppError(
        "RATE_LIMITED",
        429,
        "Too many requests — please wait a minute and try again.",
        headers={"Retry-After": str(retry_after)},
    )


def ai_refused() -> AppError:
    return AppError("AI_REFUSED", 422, "The AI couldn't summarize this page.")


def ai_unavailable(
    message: str = "The AI service is busy — please try again shortly.",
) -> AppError:
    return AppError("AI_UNAVAILABLE", 503, message)


def internal_error() -> AppError:
    return AppError("INTERNAL_ERROR", 500, "Something went wrong on our side.")
