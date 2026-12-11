export type NormalizeResult =
  | { ok: true; url: string }
  | { ok: false; error: string }

const MAX_LENGTH = 2048

/**
 * Client-side check before calling the API: trims the input, adds https://
 * when no scheme is given, and rejects obvious mistakes. The server repeats
 * the real validation (including blocking private addresses).
 */
export function normalizeUrl(raw: string): NormalizeResult {
  let input = raw.trim()
  if (!input) {
    return { ok: false, error: 'Please enter a web address.' }
  }
  if (!input.includes('://')) {
    input = `https://${input}`
  }
  if (input.length > MAX_LENGTH) {
    return { ok: false, error: 'That web address is too long.' }
  }
  if (/\s/.test(input)) {
    return { ok: false, error: "That doesn't look like a valid web address." }
  }

  let parsed: URL
  try {
    parsed = new URL(input)
  } catch {
    return { ok: false, error: "That doesn't look like a valid web address." }
  }

  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return { ok: false, error: 'Only http and https web addresses are supported.' }
  }

  const host = parsed.hostname
  const looksLikeHost = host.includes('.') || host.startsWith('[') || host === 'localhost'
  if (!host || !looksLikeHost) {
    return { ok: false, error: "That doesn't look like a valid web address." }
  }

  return { ok: true, url: input }
}
