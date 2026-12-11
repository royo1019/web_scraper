import { describe, expect, it } from 'vitest'
import { normalizeUrl } from './normalizeUrl'

describe('normalizeUrl', () => {
  it('adds https:// when the scheme is missing', () => {
    expect(normalizeUrl('example.com/page')).toEqual({ ok: true, url: 'https://example.com/page' })
  })

  it('trims surrounding whitespace', () => {
    expect(normalizeUrl('  https://example.com  ')).toEqual({ ok: true, url: 'https://example.com' })
  })

  it('keeps http and https URLs as they are', () => {
    expect(normalizeUrl('http://example.com')).toEqual({ ok: true, url: 'http://example.com' })
    expect(normalizeUrl('https://en.wikipedia.org/wiki/Tide_pool?x=1#top')).toEqual({
      ok: true,
      url: 'https://en.wikipedia.org/wiki/Tide_pool?x=1#top',
    })
  })

  it.each(['', '   '])('rejects empty input %j', (raw) => {
    expect(normalizeUrl(raw)).toEqual({ ok: false, error: 'Please enter a web address.' })
  })

  it.each(['ftp://example.com', 'file:///etc/passwd', 'javascript://alert(1)'])(
    'rejects non-http scheme %s',
    (raw) => {
      expect(normalizeUrl(raw).ok).toBe(false)
    },
  )

  it.each(['hello', 'https://', 'exa mple.com', 'https://exa mple.com', 'https://:80'])(
    'rejects malformed input %j',
    (raw) => {
      expect(normalizeUrl(raw).ok).toBe(false)
    },
  )

  it('rejects overlong URLs', () => {
    const result = normalizeUrl(`https://example.com/${'a'.repeat(2100)}`)
    expect(result).toEqual({ ok: false, error: 'That web address is too long.' })
  })
})
