import { useState, useEffect, useCallback } from 'react'
import { getThreads } from '../api/client'

export default function useThread(email) {
  const [thread, setThread] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const refetch = useCallback(async () => {
    if (!email) {
      setThread(null)
      return
    }
    setLoading(true)
    setError(null)
    try {
      const data = await getThreads(email)
      setThread(data)
    } catch (err) {
      setError(err.message || 'Failed to fetch thread')
      setThread(null)
    } finally {
      setLoading(false)
    }
  }, [email])

  useEffect(() => {
    refetch()
  }, [refetch])

  return { thread, loading, error, refetch }
}
