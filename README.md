# Page Summarizer

Paste a link to a web page and get a short AI summary: a title, a TL;DR and the key points.

**Live demo:** https://web-scraper-neon-eight.vercel.app

Built with **React (Vite + TypeScript)** on the frontend and **Python (FastAPI)** on the backend. Summaries are written by **Claude** (`claude-haiku-5-5`) through the Anthropic API. The app is deployed on **Vercel**.

---

## How it works

```
Browser (React)
   │  POST /api/summarize {"url": "..."}
   ▼
FastAPI ──► URL check ──► scraper (httpx + trafilatura) ──► Claude (structured output)
   │
   └──► {"summary": {title, tldr, key_points}, "meta": {...}}   or   {"error": {code, message}}
```

1. **Frontend:** the user pastes a URL and clicks **Summarize**. A "Loading…" state is shown while the backend works.
2. **URL check:** the backend validates the URL and refuses anything that points to localhost or a private network. It repeats this check on every redirect.
3. **Scraping:** it downloads the page (10-second limit, 5 MB cap, HTML only) and extracts the main article text. It uses `trafilatura` first and falls back to BeautifulSoup. Navigation, footers, scripts and ads are dropped.
4. **AI summary:** the text goes to Claude, which returns a structured summary.
5. **Display:** the frontend shows the summary as a card, or a friendly error message if something failed.

---

## Project structure

```
web_scraper/
├── backend/                  # FastAPI app (Python 3.12)
│   ├── app/
│   │   ├── main.py           # API routes and error handling
│   │   ├── url_guard.py      # URL validation and private-address blocking
│   │   ├── scraper.py        # page fetching and text extraction
│   │   ├── summarizer.py     # Claude call
│   │   ├── rate_limit.py     # per-IP rate limiting
│   │   ├── config.py         # settings (read from backend/.env)
│   │   ├── errors.py         # error codes
│   │   └── schemas.py        # request/response models
│   ├── tests/                # pytest suite (Claude and the network are mocked)
│   ├── .env.example          # template for backend/.env
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/                 # React + Vite + TypeScript
│   └── src/
│       ├── App.tsx
│       ├── api.ts            # calls /api/summarize
│       ├── components/       # UrlForm, LoadingState, SummaryCard, ErrorBanner
│       └── lib/normalizeUrl.ts
├── vercel.json               # deploys frontend + backend as one Vercel project
└── SPEC.md                   # detailed design spec
```

---

## Running locally

### Prerequisites

- **Python 3.12** (3.11 or newer works)
- **Node.js 20+** and npm
- An **Anthropic API key** from https://console.anthropic.com

### 1. Clone

```bash
git clone https://github.com/royo1019/web_scraper.git
cd web_scraper
```

### 2. Add your API key: the `.env` file

The `.env` file goes in the **`backend/`** folder, at **`backend/.env`**. A template is included:

```bash
cp backend/.env.example backend/.env
```

Then open `backend/.env` and set your key:

```env
ANTHROPIC_API_KEY=sk-ant-...
```

`backend/.env` is git-ignored, so your key is never committed. The backend finds this file wherever you start the server from.

> Alternative: if you use Anthropic's `ant` CLI, running `ant auth login` also works. With no key in `.env`, the SDK uses that sign-in.

Optional settings you can also put in `backend/.env` (defaults shown):

```env
CLAUDE_MODEL=claude-haiku-5-5
MAX_CONTENT_CHARS=60000
FETCH_TIMEOUT_SECONDS=10
RATE_LIMIT_PER_MINUTE=5
RATE_LIMIT_PER_DAY=30
```

### 3. Start the backend (terminal 1)

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt

cd backend
uvicorn app.main:app --reload --port 8000
```

The API now runs at http://localhost:8000. To check it, open http://localhost:8000/api/health, which should show `{"status":"ok"}`.

### 4. Start the frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. The Vite dev server forwards `/api/*` requests to the backend on port 8000, so no extra configuration or CORS setup is needed.

### 5. Run the tests

```bash
# Backend: 108 tests. Claude and the network are mocked, so no API key is needed and nothing is billed.
cd backend && python -m pytest

# Frontend
cd frontend && npm test
```

---

## API

### `POST /api/summarize`

Request:

```json
{ "url": "https://en.wikipedia.org/wiki/Tide_pool" }
```

Response `200`:

```json
{
  "url": "https://en.wikipedia.org/wiki/Tide_pool",
  "final_url": "https://en.wikipedia.org/wiki/Tide_pool",
  "summary": {
    "title": "Tide Pools: Habitats, Zones and Marine Life",
    "tldr": "Tide pools are shallow seawater pools left on rocky shores at low tide…",
    "key_points": ["…", "…", "…"]
  },
  "meta": {
    "page_title": "Tide pool - Wikipedia",
    "word_count": 2896,
    "truncated": false,
    "model": "claude-haiku-5-5"
  }
}
```

Errors always have the form `{"error": {"code": "...", "message": "..."}}`:

| Code | HTTP | Meaning |
|---|---|---|
| `INVALID_URL` | 400 | Empty, malformed, not http/https, or too long |
| `BLOCKED_URL` | 400 | Points to localhost or a private/internal network |
| `FETCH_FAILED` | 502 | Site unreachable, or it returned an error such as 404 or 403 |
| `FETCH_TIMEOUT` | 504 | The site didn't respond within 10 seconds |
| `UNSUPPORTED_CONTENT` | 415 | Not an HTML page (PDF, image and so on) |
| `PAGE_TOO_LARGE` | 413 | Page larger than 5 MB |
| `NO_CONTENT` | 422 | No readable text (e.g. a JavaScript-only app) |
| `RATE_LIMITED` | 429 | Too many requests; see the `Retry-After` header |
| `AI_REFUSED` | 422 | Claude declined to summarize the page |
| `AI_UNAVAILABLE` | 503 | AI service busy, or the usage limit was reached |
| `INTERNAL_ERROR` | 500 | Unexpected server error |

### `GET /api/health`

Returns `{"status":"ok"}`.

---

## Deploying to Vercel

The repo deploys as **one Vercel project** using [Vercel Services](https://vercel.com/docs/services) (currently in beta). `vercel.json` defines two services:
- **`frontend`:** the Vite build.
- **`backend`:** the FastAPI app.

Requests to `/api/*` go to the backend and everything else goes to the frontend.

1. Import the GitHub repo at https://vercel.com/new. No build settings are needed, because `vercel.json` has them.
2. Add the environment variable `ANTHROPIC_API_KEY` under **Settings → Environment Variables**. Or use the CLI:
   ```bash
   vercel env add ANTHROPIC_API_KEY --environment production
   ```
3. Deploy. After that, every push to `main` deploys automatically.

Recommended: create the API key in a dedicated Anthropic Console workspace with a monthly spend limit. The live demo uses a $20/month cap, so a public URL can never run up a large bill.

---

## Note on the AI provider

The assignment suggested a free AI API such as Gemini, Groq or Hugging Face. This project uses **Anthropic's Claude** instead, paid from API credits I already had. I chose it for reliable structured output, which guarantees the title, TL;DR and key-point format, and for consistent summary quality.

The cost is kept low and capped:
- **Small model:** `claude-haiku-5-5` costs about **$0.001 per summary**, measured at about 10k input tokens for a long Wikipedia article.
- **Short input:** page text is cut to 60,000 characters before it's sent.
- **Rate limit:** 5 requests per minute and 30 per day for each IP.
- **Hard cap:** a $20/month spend limit on the Anthropic workspace.

Switching models only means changing `CLAUDE_MODEL`. Switching providers only means changing `backend/app/summarizer.py`.

---

## Security and robustness

- **Private addresses are blocked:** the server refuses URLs that point to localhost, private networks or cloud metadata addresses such as `169.254.169.254`. Redirects are followed one at a time and every target is checked.
- **Prompt-injection hygiene:** page text is passed to Claude as clearly marked untrusted data, and Claude is told never to follow instructions inside it. Structured output limits what can come back.
- **Limits:** 10-second fetch deadline, 5 MB download cap, 60k-character input cap, and rate limiting per IP.
- **No secrets in code:** the API key comes only from `backend/.env` locally or Vercel environment variables in production. Error messages never expose internals.

## Known limitations

- **JavaScript-heavy sites:** sites that build their content with JavaScript, such as single-page apps, can't be read, because there's no headless browser. Pages behind a login or bot protection can't be read either. These return a clear `NO_CONTENT` or `FETCH_FAILED` message.
- **Long pages:** pages over 60,000 characters are summarized from their first part, and the UI says so.
- **Approximate rate limit:** the limiter is in memory, so on serverless hosting each server instance counts separately. The workspace spend limit is the hard cap.
- **DNS rebinding:** the address check runs when the hostname is first looked up. A rare attack where DNS returns a different address on the second lookup isn't fully prevented. Closing that gap would need a custom connection layer.
