from fastapi import FastAPI

app = FastAPI(title="Page Summarizer API")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
