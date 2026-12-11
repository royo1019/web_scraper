from fastapi import FastAPI

# Imported at startup so a missing or broken dependency (lxml, trafilatura)
# fails the deploy instead of the first request. Used by /api/summarize,
# which is added in milestone 3.
from . import scraper  # noqa: F401

app = FastAPI(title="Page Summarizer API")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
