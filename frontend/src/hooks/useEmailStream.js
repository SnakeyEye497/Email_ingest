import { useState, useEffect, useRef } from 'react'

export default function useEmailStream() {
  const [events, setEvents] = useState([])
  const [connected, setConnected] = useState(false)
  const wsRef = useRef(null)

  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/events`)
    wsRef.current = ws

    ws.onopen = () => setConnected(true)
    ws.onclose = () => setConnected(false)
    ws.onerror = () => setConnected(false)

    ws.onmessage = (msg) => {
      try {
        const data = JSON.parse(msg.data)
        setEvents((prev) => [...prev, data])
      } catch {
        setEvents((prev) => [...prev, { raw: msg.data }])
      }
    }

    return () => {
      ws.close()
      wsRef.current = null
    }
  }, [])

  return { events, connected }
}
