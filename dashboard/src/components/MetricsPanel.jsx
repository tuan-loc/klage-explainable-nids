import { useEffect, useState } from 'react'
import {
  fetchBaselineComparison,
  fetchConfusionMatrix,
  fetchPruningSummary,
  staticUrl,
} from '../api'

function MetricImage({ name, alt }) {
  const [missing, setMissing] = useState(false)
  if (missing) {
    return <div className="detail-empty">{name} not generated yet - rerun the corresponding notebook.</div>
  }
  return <img className="metric-image" src={staticUrl(name)} alt={alt} onError={() => setMissing(true)} />
}

export default function MetricsPanel() {
  const [baseline, setBaseline] = useState([])
  const [confusion, setConfusion] = useState(null)
  const [pruning, setPruning] = useState(null)

  useEffect(() => {
    fetchBaselineComparison().then(setBaseline).catch(() => {})
    fetchConfusionMatrix().then(setConfusion).catch(() => {})
    fetchPruningSummary().then(setPruning).catch(() => {})
  }, [])

  return (
    <div className="metrics-grid">
      <div className="panel">
        <div className="panel-header">Model Comparison</div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Model</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1</th>
            </tr>
          </thead>
          <tbody>
            {baseline.map((row) => (
              <tr key={row.model}>
                <td>{row.model}</td>
                <td>{(row.accuracy * 100).toFixed(1)}%</td>
                <td>{(row.precision_macro * 100).toFixed(1)}%</td>
                <td>{(row.recall_macro * 100).toFixed(1)}%</td>
                <td>{(row.f1_macro * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <div className="panel-header">Confusion Matrix (Graph-BERT)</div>
        {confusion && (
          <table className="data-table small">
            <thead>
              <tr>
                <th />
                {confusion.labels.map((l) => <th key={l}>{l}</th>)}
              </tr>
            </thead>
            <tbody>
              {confusion.matrix.map((row, i) => (
                <tr key={confusion.labels[i]}>
                  <th>{confusion.labels[i]}</th>
                  {row.map((v, j) => <td key={j}>{v}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="panel">
        <div className="panel-header">Graph Pruning Summary</div>
        {pruning && (
          <table className="kv-table">
            <tbody>
              <tr><td>Original nodes</td><td>{pruning.original_nodes}</td></tr>
              <tr><td>Pruned nodes</td><td>{pruning.pruned_nodes}</td></tr>
              <tr><td>Prune fraction</td><td>{(pruning.prune_fraction * 100).toFixed(1)}%</td></tr>
              <tr><td>All categories represented</td><td>{String(pruning.all_categories_represented)}</td></tr>
            </tbody>
          </table>
        )}
      </div>

      <div className="panel">
        <div className="panel-header">Knowledge Graph</div>
        <MetricImage name="knowledge_graph_overview.png" alt="KG overview" />
      </div>

      <div className="panel">
        <div className="panel-header">Ablation Scores (Sentence-BERT)</div>
        <MetricImage name="ablation_scores.png" alt="ablation scores" />
      </div>

      <div className="panel">
        <div className="panel-header">LLM-as-Judge - General</div>
        <MetricImage name="llm_judge_scores_general.png" alt="judge general" />
      </div>

      <div className="panel">
        <div className="panel-header">LLM-as-Judge - Domain-specific</div>
        <MetricImage name="llm_judge_scores_domain.png" alt="judge domain" />
      </div>
    </div>
  )
}
