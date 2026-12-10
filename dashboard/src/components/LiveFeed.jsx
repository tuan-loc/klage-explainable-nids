import { useEffect, useRef, useState } from 'react'
import { WS_URL_SIMULATE, WS_URL_CAPTURE } from '../api'

const MAX_EVENTS = 60

export default function LiveFeed({ selectedConnectionIdx, onSelect }) {
  const [mode, setMode] = useState('simulate')
  const [events, setEvents] = useState([])
  const [connected, setConnected] = useState(false)
  const socketRef = useRef(null)

  useEffect(() => {
    setEvents([])
    const url = mode === 'capture' ? WS_URL_CAPTURE : WS_URL_SIMULATE
    const socket = new WebSocket(url)
    socketRef.current = socket

    socket.onopen = () => setConnected(true)
    socket.onclose = () => setConnected(false)
    socket.onerror = () => setConnected(false)
    socket.onmessage = (msg) => {
      const event = JSON.parse(msg.data)
      setEvents((prev) => [event, ...prev].slice(0, MAX_EVENTS))
    }

    return () => socket.close()
  }, [mode])

  return (
    <div className="panel feed-panel">
      <div className="panel-header">
        <span>Live Traffic Feed ({mode === 'capture' ? 'real capture' : 'simulated replay'})</span>
        <span className={`status-dot ${connected ? 'on' : 'off'}`} />
      </div>
      <div className="mode-tabs">
        <button className={mode === 'simulate' ? 'active' : ''} onClick={() => setMode('simulate')}>
          Simulate
        </button>
        <button className={mode === 'capture' ? 'active' : ''} onClick={() => setMode('capture')}>
          Capture
        </button>
      </div>
      <div className="feed-list">
        {events.map((event, i) => (
          <div
            key={`${event.connection_idx}-${i}`}
            className={`feed-row ${event.scenario === 'Malicious' ? 'malicious' : 'benign'} ${
              selectedConnectionIdx === event.connection_idx ? 'selected' : ''
            }`}
            onClick={() => onSelect(event.connection_idx)}
          >
            <div className="feed-row-main">
              <span className="feed-label">{event.predicted_attack_type}</span>
              <span className="feed-ports">
                {event.source_port} to {event.destination_port}
              </span>
            </div>
            <div className="feed-row-sub">
              <span>{event.protocol}</span>
              {event.status && (
                <span className={event.status === 'correct' ? 'ok' : 'bad'}>{event.status}</span>
              )}
              {event.has_reports && <span className="tag">report</span>}
            </div>
          </div>
        ))}
        {events.length === 0 && <div className="feed-empty">Waiting for events...</div>}
      </div>
    </div>
  )
}
