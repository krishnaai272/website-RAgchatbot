const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

class APIError extends Error {
  constructor(message, status = null, payload = null) {
    super(message)
    this.name = 'APIError'
    this.status = status
    this.payload = payload
  }
}

/**
 * POST /api/v1/ask with fetch, timeout, and retry.
 * - question: string
 * - options: { timeoutMs, retries }
 */
export async function askQuestion(question, options = {}) {
  const timeoutMs = options.timeoutMs ?? 30000
  const retries = options.retries ?? 2
  const url = `${API_BASE}/api/v1/ask`

  let attempt = 0
  let lastErr = null
  const maxBackoff = 2000

  while (attempt <= retries) {
    const controller = new AbortController()
    const signal = controller.signal
    const body = JSON.stringify({ question })

    const timer = setTimeout(() => controller.abort(), timeoutMs)

    try {
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body,
        signal,
      })
      clearTimeout(timer)

      if (!res.ok) {
        // try to parse structured error
        const json = await res.json().catch(() => null)
        const detailMsg = Array.isArray(json?.detail) ? json.detail[0]?.msg : null
        const message =
          detailMsg ||
          json?.error?.message ||
          `HTTP ${res.status}`
        throw new APIError(message, res.status, json)
      }

      const data = await res.json()
      return data
    } catch (err) {
      clearTimeout(timer)
      lastErr = err
      // aborts and network issues are retriable; APIError with 5xx retriable
      const isAbort = err.name === 'AbortError'
      const isNetwork = err instanceof TypeError
      const isServerErr = err instanceof APIError && err.status && err.status >= 500

      if (attempt < retries && (isAbort || isNetwork || isServerErr)) {
        const backoff = Math.min(maxBackoff, 100 * Math.pow(2, attempt))
        await sleep(backoff)
        attempt += 1
        continue
      }

      // non-retriable or exhausted
      if (err instanceof APIError) throw err
      if (err.name === 'AbortError') throw new APIError('Request timed out', null, null)
      throw new APIError(err.message || 'Network error', null, null)
    }
  }

  throw new APIError(lastErr?.message || 'Unknown error')
}

