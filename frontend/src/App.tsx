import { useRef, useState } from 'react'
import { ApiError, summarizeUrl, type SummarizeResponse } from './api'
import { ErrorBanner } from './components/ErrorBanner'
import { LoadingState } from './components/LoadingState'
import { SummaryCard } from './components/SummaryCard'
import { UrlForm } from './components/UrlForm'

type State =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: SummarizeResponse }
  | { status: 'error'; error: ApiError; url: string }

export default function App() {
  const [state, setState] = useState<State>({ status: 'idle' })
  const inFlight = useRef<AbortController | null>(null)

  async function summarize(url: string) {
    // A new request replaces any one still running.
    inFlight.current?.abort()
    const controller = new AbortController()
    inFlight.current = controller

    setState({ status: 'loading' })
    try {
      const data = await summarizeUrl(url, controller.signal)
      if (!controller.signal.aborted) setState({ status: 'success', data })
    } catch (err) {
      if (controller.signal.aborted) return
      const error =
        err instanceof ApiError
          ? err
          : new ApiError('INTERNAL_ERROR', 'Something went wrong on our side.')
      setState({ status: 'error', error, url })
    }
  }

  return (
    <div className="page">
      <header className="hero">
        <h1>Page Summarizer</h1>
        <p>Paste a link to any article or web page and get a short AI summary.</p>
      </header>

      <main>
        <UrlForm loading={state.status === 'loading'} onSubmit={summarize} />

        <div className="result" aria-live="polite" aria-busy={state.status === 'loading'}>
          {state.status === 'loading' && <LoadingState />}
          {state.status === 'success' && <SummaryCard data={state.data} />}
          {state.status === 'error' && (
            <ErrorBanner error={state.error} onRetry={() => summarize(state.url)} />
          )}
        </div>
      </main>

      <footer className="site-footer">
        Built with React, FastAPI and Claude ·{' '}
        <a href="https://github.com/royo1019/web_scraper" target="_blank" rel="noopener noreferrer">
          Source on GitHub
        </a>
      </footer>
    </div>
  )
}
