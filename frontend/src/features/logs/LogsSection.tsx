import { API_BASE, buildAuthHeaders } from '../../api/client'
import { QueryLogInfo } from '../../types'

interface LogsSectionProps {
  token: string
  logs: QueryLogInfo[]
  onRefresh: () => Promise<void>
}

// tabela logow zapytan wyslanych do czatu razem z opcja ich usuwania
export function LogsSection({ token, logs, onRefresh }: LogsSectionProps) {
  const handleDeleteLog = async (logId: string) => {
    const res = await fetch(`${API_BASE}/logs/${logId}`, {
      method: 'DELETE',
      headers: buildAuthHeaders(token),
    })
    if (res.ok) await onRefresh()
  }

  const handleClearLogs = async () => {
    if (!window.confirm('Wyczyścić wszystkie logi?')) return
    const res = await fetch(`${API_BASE}/logs`, {
      method: 'DELETE',
      headers: buildAuthHeaders(token),
    })
    if (res.ok) await onRefresh()
  }

  return (
    <div className="content">
      <div className="section-box">
        <div className="section-header">
          <h3>Logi zapytań ({logs.length})</h3>
          {logs.length > 0 && (
            <button className="btn secondary sm" onClick={() => void handleClearLogs()}>
              Wyczyść logi
            </button>
          )}
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Zapytanie</th>
              <th>Chunki</th>
              <th>Podobieństwo</th>
              <th>Fallback</th>
              <th>Czas</th>
              <th>Akcja</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((l) => (
              <tr key={l.id}>
                <td>{l.query}</td>
                <td>{l.matched_chunks}</td>
                <td>{l.top_similarity !== null ? Math.round(l.top_similarity * 100) + '%' : '—'}</td>
                <td>{l.used_fallback ? 'Tak' : 'Nie'}</td>
                <td>{l.latency_ms} ms</td>
                <td>
                  <button className="btn secondary sm" onClick={() => void handleDeleteLog(l.id)}>
                    Usuń
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
