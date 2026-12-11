import type { SummarizeResponse } from '../api'

function displayHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

export function SummaryCard({ data }: { data: SummarizeResponse }) {
  const { summary, meta, final_url } = data

  return (
    <article className="summary" aria-labelledby="summary-title">
      <a className="summary__source" href={final_url} target="_blank" rel="noopener noreferrer">
        {displayHost(final_url)} ↗
      </a>
      <h2 id="summary-title" className="summary__title">
        {summary.title}
      </h2>

      <section className="summary__tldr" aria-label="TL;DR">
        <span className="summary__label">TL;DR</span>
        <p>{summary.tldr}</p>
      </section>

      {summary.key_points.length > 0 && (
        <section aria-label="Key points">
          <h3 className="summary__subheading">Key points</h3>
          <ul className="summary__points">
            {summary.key_points.map((point, index) => (
              <li key={index}>{point}</li>
            ))}
          </ul>
        </section>
      )}

      <footer className="summary__meta">
        <span>{meta.word_count.toLocaleString()} words on the page</span>
        <span aria-hidden="true">·</span>
        <span>Summarized by {meta.model}</span>
        {meta.truncated && (
          <p className="summary__note">
            This page is long, so the summary covers its first part.
          </p>
        )}
      </footer>
    </article>
  )
}
