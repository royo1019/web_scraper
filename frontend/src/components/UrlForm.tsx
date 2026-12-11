import { useState, type FormEvent } from 'react'
import { normalizeUrl } from '../lib/normalizeUrl'

interface Props {
  loading: boolean
  onSubmit: (url: string) => void
}

export function UrlForm({ loading, onSubmit }: Props) {
  const [value, setValue] = useState('')
  const [hint, setHint] = useState<string | null>(null)

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const result = normalizeUrl(value)
    if (!result.ok) {
      setHint(result.error)
      return
    }
    setHint(null)
    onSubmit(result.url)
  }

  return (
    <form className="url-form" onSubmit={handleSubmit} noValidate>
      <label htmlFor="url-input" className="visually-hidden">
        Web page URL
      </label>
      <div className="url-form__row">
        <input
          id="url-input"
          type="url"
          inputMode="url"
          autoComplete="url"
          spellCheck={false}
          placeholder="https://example.com/article"
          value={value}
          onChange={(event) => {
            setValue(event.target.value)
            if (hint) setHint(null)
          }}
          aria-invalid={hint ? true : undefined}
          aria-describedby={hint ? 'url-hint' : undefined}
          autoFocus
        />
        <button type="submit" disabled={loading || !value.trim()}>
          {loading ? 'Summarizing…' : 'Summarize'}
        </button>
      </div>
      {hint && (
        <p id="url-hint" className="url-form__hint" role="alert">
          {hint}
        </p>
      )}
    </form>
  )
}
