import { useEffect, useState } from 'react'

type Status = 'checking' | 'ok' | 'error'

export default function App() {
  const [status, setStatus] = useState<Status>('checking')

  useEffect(() => {
    fetch('/api/health')
      .then((res) => (res.ok ? res.json() : Promise.reject(res.status)))
      .then((data: { status: string }) => setStatus(data.status === 'ok' ? 'ok' : 'error'))
      .catch(() => setStatus('error'))
  }, [])

  return (
    <main className="container">
      <h1>Page Summarizer</h1>
      <p>Paste a URL and get an AI summary. (Coming soon.)</p>
      <p className={`status status-${status}`}>Backend: {status}</p>
    </main>
  )
}
