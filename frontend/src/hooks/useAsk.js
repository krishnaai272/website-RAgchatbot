import { useState, useRef, useCallback, useEffect } from 'react'
import { askQuestion } from '../services/api'

export default function useAsk({ timeoutMs = 30000, retries = 2 } = {}) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const isMounted = useRef(true)

  // keep last response for callers
  const ask = useCallback(
    async (question) => {
      setLoading(true)
      setError(null)
      try {
        const res = await askQuestion(question, { timeoutMs, retries })
        if (!isMounted.current) return null
        setLoading(false)
        return res
      } catch (err) {
        if (!isMounted.current) return null
        setError(err)
        setLoading(false)
        throw err
      }
    },
    [timeoutMs, retries]
  )

  // cleanup on unmount
  useEffect(() => {
    isMounted.current = true
    return () => {
      isMounted.current = false
    }
  }, [])

  return { ask, loading, error }
}
