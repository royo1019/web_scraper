export interface PageSummary {
  title: string
  tldr: string
  key_points: string[]
}

export interface SummarizeResponse {
  url: string
  final_url: string
  summary: PageSummary
  meta: {
    page_title: string
    word_count: number
    truncated: boolean
    model: string
  }
}

/** Server error codes plus two the browser produces itself. */
export type ErrorCode =
  | 'INVALID_URL'
  | 'BLOCKED_URL'
  | 'FETCH_FAILED'
  | 'FETCH_TIMEOUT'
  | 'UNSUPPORTED_CONTENT'
  | 'PAGE_TOO_LARGE'
  | 'NO_CONTENT'
  | 'RATE_LIMITED'
  | 'AI_REFUSED'
  | 'AI_UNAVAILABLE'
  | 'INTERNAL_ERROR'
  | 'CLIENT_TIMEOUT'
  | 'NETWORK_ERROR'

export class ApiError extends Error {
  readonly code: ErrorCode
  readonly retryAfter: number | null

  constructor(code: ErrorCode, message: string, retryAfter: number | null = null) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.retryAfter = retryAfter
  }
}

const CLIENT_TIMEOUT_MS = 65_000

/**
 * POST /api/summarize. Rejects with ApiError on any failure.
 * Aborting `signal` (e.g. a newer request replaced this one) rejects with
 * the browser's AbortError, which callers should ignore.
 */
export async function summarizeUrl(url: string, signal: AbortSignal): Promise<SummarizeResponse> {
  const timeout = AbortSignal.timeout(CLIENT_TIMEOUT_MS)
  const combined = AbortSignal.any([signal, timeout])

  let response: Response
  try {
    response = await fetch('/api/summarize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
      signal: combined,
    })
  } catch (err) {
    if (signal.aborted) throw err
    if (timeout.aborted) {
      throw new ApiError('CLIENT_TIMEOUT', 'This is taking too long. Please try again.')
    }
    throw new ApiError('NETWORK_ERROR', "Can't reach the server. Check your connection and try again.")
  }

  let body: unknown = null
  try {
    body = await response.json()
  } catch {
    // Non-JSON body (e.g. a proxy error page): handled below.
  }

  if (response.ok && body && typeof body === 'object' && 'summary' in body) {
    return body as SummarizeResponse
  }

  const error = (body as { error?: { code?: string; message?: string } } | null)?.error
  const retryAfter = Number(response.headers.get('Retry-After')) || null
  if (error?.code && error.message) {
    throw new ApiError(error.code as ErrorCode, error.message, retryAfter)
  }
  throw new ApiError('INTERNAL_ERROR', 'Something went wrong on our side.')
}
