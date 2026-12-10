import { useState } from 'react'
import LiveFeed from './components/LiveFeed'
import GraphView from './components/GraphView'
import DetailPanel from './components/DetailPanel'
import MetricsPanel from './components/MetricsPanel'
import './App.css'

export default function App() {
  const [tab, setTab] = useState('live')
  const [selectedConnectionIdx, setSelectedConnectionIdx] = useState(null)

  return (
    <div className="app">
      <header className="app-header">
        <h1>KLAGE-Lite</h1>
        <nav>
          <button className={tab === 'live' ? 'active' : ''} onClick={() => setTab('live')}>
            Live Detection
          </button>
          <button className={tab === 'metrics' ? 'active' : ''} onClick={() => setTab('metrics')}>
            Metrics
          </button>
        </nav>
      </header>

      {tab === 'live' ? (
        <main className="live-layout">
          <LiveFeed selectedConnectionIdx={selectedConnectionIdx} onSelect={setSelectedConnectionIdx} />
          <GraphView focusConnectionIdx={selectedConnectionIdx} />
          <DetailPanel connectionIdx={selectedConnectionIdx} />
        </main>
      ) : (
        <main className="metrics-layout">
          <MetricsPanel />
        </main>
      )}
    </div>
  )
}
