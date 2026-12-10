import { useEffect, useState } from 'react'
import { fetchConnectionDetail, explainConnection, generateReport } from '../api'

const REPORT_MODES = ['base', 'int', 'adv']

export default function DetailPanel({ connectionIdx }) {
  const [detail, setDetail] = useState(null)
  const [activeMode, setActiveMode] = useState('adv')
  const [error, setError] = useState(null)
  const [explainBusy, setExplainBusy] = useState(false)
  const [explainError, setExplainError] = useState(null)
  const [reportBusy, setReportBusy] = useState(false)
  const [reportError, setReportError] = useState(null)

  useEffect(() => {
    if (connectionIdx == null) {
      setDetail(null)
      return
    }
    let cancelled = false
    setError(null)
    setExplainError(null)
    setReportError(null)
    fetchConnectionDetail(connectionIdx)
      .then((data) => {
        if (!cancelled) setDetail(data)
      })
      .catch((e) => !cancelled && setError(String(e)))
    return () => {
      cancelled = true
    }
  }, [connectionIdx])

  async function handleExplain() {
    setExplainBusy(true)
    setExplainError(null)
    try {
      const explanation = await explainConnection(connectionIdx)
      setDetail((prev) => ({ ...prev, explanation }))
    } catch (e) {
      setExplainError(String(e))
    } finally {
      setExplainBusy(false)
    }
  }

  async function handleGenerateReport(mode) {
    setReportBusy(true)
    setReportError(null)
    try {
      const { report } = await generateReport(connectionIdx, mode)
      setDetail((prev) => ({ ...prev, reports: { ...(prev.reports || {}), [mode]: report } }))
      setActiveMode(mode)
    } catch (e) {
      setReportError(String(e))
    } finally {
      setReportBusy(false)
    }
  }

  function handleDownloadReport(mode) {
    const text = detail?.reports?.[mode]
    if (!text) return
    const header = [
      `# LLM Report - Connection #${connectionIdx}`,
      '',
      `- Mode: ${mode}`,
      `- Predicted attack type: ${detail.connection?.Predicted_Attack_Type ?? 'unknown'}`,
      `- Source port: ${detail.connection?.Source_Port}`,
      `- Destination port: ${detail.connection?.Destination_Port}`,
      `- Protocol: ${detail.connection?.Protocol}`,
      '',
      '---',
      '',
    ].join('\n')
    const blob = new Blob([header + text + '\n'], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `report_connection_${connectionIdx}_${mode}.md`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  }

  if (connectionIdx == null) {
    return (
      <div className="panel detail-panel">
        <div className="panel-header">Details</div>
        <div className="detail-empty">Select a flow from the live feed to inspect it.</div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="panel detail-panel">
        <div className="panel-header">Details</div>
        <div className="error">{error}</div>
      </div>
    )
  }

  if (!detail) {
    return (
      <div className="panel detail-panel">
        <div className="panel-header">Details</div>
        <div className="detail-empty">Loading...</div>
      </div>
    )
  }

  const { connection, explanation, reports } = detail

  return (
    <div className="panel detail-panel">
      <div className="panel-header">Connection #{connectionIdx}</div>
      <div className="detail-section">
        <table className="kv-table">
          <tbody>
            <tr><td>Source port</td><td>{connection.Source_Port}</td></tr>
            <tr><td>Destination port</td><td>{connection.Destination_Port}</td></tr>
            <tr><td>Protocol</td><td>{connection.Protocol}</td></tr>
            <tr><td>Predicted</td><td>{connection.Predicted_Attack_Type}</td></tr>
            <tr><td>True label</td><td>{connection.True_Attack_Type ?? 'unknown (real capture)'}</td></tr>
            <tr><td>Scenario</td><td>{connection.Scenario}</td></tr>
            {connection.Status && (
              <tr><td>Status</td><td className={connection.Status === 'correct' ? 'ok' : 'bad'}>{connection.Status}</td></tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="detail-section">
        <h4>LIME / SHAP Explanation</h4>
        {explanation ? (
          <ul className="feature-list">
            {(explanation.top_features || explanation.lime?.top_features || []).map((f, i) => (
              <li key={i}>
                <span>{f.feature}</span>
                <span className={f.weight >= 0 ? 'ok' : 'bad'}>{f.weight.toFixed(5)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="detail-empty">
            No precomputed explanation for this flow.
            <button onClick={handleExplain} disabled={explainBusy}>
              {explainBusy ? 'Explaining...' : 'Generate on demand'}
            </button>
            {explainError && <div className="error">{explainError}</div>}
          </div>
        )}
      </div>

      <div className="detail-section">
        <h4>LLM Report</h4>
        <div className="mode-tabs">
          {REPORT_MODES.map((mode) => (
            <button
              key={mode}
              className={activeMode === mode ? 'active' : ''}
              onClick={() => setActiveMode(mode)}
              disabled={!(reports && reports[mode])}
            >
              {mode}
            </button>
          ))}
        </div>
        {reports && reports[activeMode] ? (
          <>
            <pre className="report-text">{reports[activeMode]}</pre>
            <button onClick={() => handleDownloadReport(activeMode)}>Download .md</button>
          </>
        ) : (
          <div className="detail-empty">
            No report for mode "{activeMode}" yet.
            <button onClick={() => handleGenerateReport(activeMode)} disabled={reportBusy}>
              {reportBusy ? 'Generating...' : 'Generate on demand'}
            </button>
            {reportError && <div className="error">{reportError}</div>}
          </div>
        )}
      </div>
    </div>
  )
}
