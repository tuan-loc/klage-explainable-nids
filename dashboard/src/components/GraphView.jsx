import { useEffect, useRef, useState } from 'react'
import { DataSet } from 'vis-data'
import { Network } from 'vis-network'
import { fetchGraphForConnection, fetchGraphOverview } from '../api'

const NODE_COLOR = {
  sp: '#e74c3c',
  dp: '#2ecc71',
  at: '#3498db',
}

const EDGE_COLOR = {
  caused: '#f1c40f',
  connected: '#e67e22',
}

function toVisData(graph, focus) {
  const nodes = graph.nodes.map((n) => ({
    id: n.id,
    label: n.label,
    color: NODE_COLOR[n.type],
    size: focus && Object.values(focus).includes(n.id) ? 26 : 14,
    font: {
      size: focus && Object.values(focus).includes(n.id) ? 14 : 0,
      color: '#e6edf3',
      strokeWidth: 3,
      strokeColor: '#0f1420',
    },
  }))
  const edges = graph.edges.map((e, i) => ({
    id: i,
    from: e.source,
    to: e.target,
    color: EDGE_COLOR[e.relation],
  }))
  return { nodes: new DataSet(nodes), edges: new DataSet(edges) }
}

export default function GraphView({ focusConnectionIdx }) {
  const containerRef = useRef(null)
  const networkRef = useRef(null)
  const [mode, setMode] = useState('focus')
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        setError(null)
        let graph
        let focus = null
        if (mode === 'focus' && focusConnectionIdx != null) {
          const data = await fetchGraphForConnection(focusConnectionIdx)
          graph = data
          focus = data.focus
        } else {
          graph = await fetchGraphOverview(300)
        }
        if (cancelled) return

        const visData = toVisData(graph, focus)
        const options = {
          physics: { stabilization: true, barnesHut: { gravitationalConstant: -4000, springLength: 90 } },
          interaction: { hover: true },
          nodes: { shape: 'dot', borderWidth: 1 },
          edges: { width: 1, smooth: false },
        }

        if (networkRef.current) {
          networkRef.current.setData(visData)
        } else {
          networkRef.current = new Network(containerRef.current, visData, options)
        }
        networkRef.current.once('stabilizationIterationsDone', () => {
          networkRef.current.fit({ animation: false })
        })
        networkRef.current.fit({ animation: false })
      } catch (e) {
        if (!cancelled) setError(String(e))
      }
    }

    load()
    return () => {
      cancelled = true
    }
  }, [focusConnectionIdx, mode])

  return (
    <div className="panel graph-panel">
      <div className="panel-header">
        <span>Knowledge Graph</span>
        <div className="graph-controls">
          <button className={mode === 'focus' ? 'active' : ''} onClick={() => setMode('focus')}>
            Focus on selection
          </button>
          <button className={mode === 'overview' ? 'active' : ''} onClick={() => setMode('overview')}>
            Full overview
          </button>
        </div>
      </div>
      {error && <div className="error">{error}</div>}
      <div ref={containerRef} className="graph-canvas" />
      <div className="legend">
        <span><i style={{ background: NODE_COLOR.sp }} /> source port</span>
        <span><i style={{ background: NODE_COLOR.dp }} /> destination port</span>
        <span><i style={{ background: NODE_COLOR.at }} /> attack type</span>
      </div>
    </div>
  )
}
