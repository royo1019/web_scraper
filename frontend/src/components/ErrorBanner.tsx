import type { ApiError, ErrorCode } from '../api'

const TITLES: Partial<Record<ErrorCode, string>> = {
  INVALID_URL: 'Check the address',
  BLOCKED_URL: "That address isn't allowed",
  FETCH_FAILED: "Couldn't load the page",
  FETCH_TIMEOUT: 'The page took too long',
  UNSUPPORTED_CONTENT: 'Not a web page',
  PAGE_TOO_LARGE: 'Page too large',
  NO_CONTENT: 'No readable text found',
  RATE_LIMITED: 'Slow down a little',
  AI_REFUSED: "Couldn't summarize this page",
  AI_UNAVAILABLE: 'AI service unavailable',
  CLIENT_TIMEOUT: 'This is taking too long',
  NETWORK_ERROR: 'Connection problem',
}

const HINTS: Partial<Record<ErrorCode, string>> = {
  NO_CONTENT:
    'Sites that build their content with JavaScript, or that need a login, can’t be read. Try an article or blog post.',
  UNSUPPORTED_CONTENT: 'Try a link to a regular web page instead of a file.',
  BLOCKED_URL: 'Only public websites can be summarized.',
}

// Retrying won't help for these: the user needs to change the URL.
const NO_RETRY: ErrorCode[] = ['INVALID_URL', 'BLOCKED_URL', 'UNSUPPORTED_CONTENT']

interface Props {
  error: ApiError
  onRetry: () => void
}

export function ErrorBanner({ error, onRetry }: Props) {
  const title = TITLES[error.code] ?? 'Something went wrong'
  const hint = HINTS[error.code]
  const message =
    error.code === 'RATE_LIMITED' && error.retryAfter
      ? `Too many requests. Please try again in ${formatWait(error.retryAfter)}.`
      : error.message

  return (
    <div className="error" role="alert">
      <div>
        <p className="error__title">{title}</p>
        <p className="error__message">{message}</p>
        {hint && <p className="error__hint">{hint}</p>}
      </div>
      {!NO_RETRY.includes(error.code) && (
        <button type="button" className="button-secondary" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  )
}

function formatWait(seconds: number): string {
  if (seconds < 60) return `${seconds} second${seconds === 1 ? '' : 's'}`
  const minutes = Math.ceil(seconds / 60)
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'}`
  const hours = Math.ceil(minutes / 60)
  return `${hours} hour${hours === 1 ? '' : 's'}`
}
