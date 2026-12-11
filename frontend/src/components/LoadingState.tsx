import { useEffect, useState } from 'react'

const SLOW_AFTER_MS = 8000

export function LoadingState() {
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), SLOW_AFTER_MS)
    return () => window.clearTimeout(timer)
  }, [])

  return (
    <div className="loading" role="status">
      <span className="spinner" aria-hidden="true" />
      <div>
        <p className="loading__title">Loading…</p>
        <p className="loading__detail">
          {slow
            ? 'Still working — long pages take a bit longer…'
            : 'Reading the page and writing a summary.'}
        </p>
      </div>
    </div>
  )
}
