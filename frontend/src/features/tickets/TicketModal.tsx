import { FormEvent } from 'react'
import { TEAMS } from '../../types'

interface TicketModalProps {
  mode: 'create' | 'edit'
  isAdmin: boolean
  title: string
  description: string
  team: string
  priority: 'low' | 'medium' | 'high'
  status: 'open' | 'in_progress' | 'resolved'
  onChangeTitle: (value: string) => void
  onChangeDescription: (value: string) => void
  onChangeTeam: (value: string) => void
  onChangePriority: (value: 'low' | 'medium' | 'high') => void
  onChangeStatus: (value: 'open' | 'in_progress' | 'resolved') => void
  onSave: (e: FormEvent) => void
  onClose: () => void
}

// okienko dodawania nowego zgloszenia lub edycji istniejacego
export function TicketModal({
  mode,
  isAdmin,
  title,
  description,
  team,
  priority,
  status,
  onChangeTitle,
  onChangeDescription,
  onChangeTeam,
  onChangePriority,
  onChangeStatus,
  onSave,
  onClose,
}: TicketModalProps) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={onSave}>
        <div className="section-header" style={{ marginBottom: 0 }}>
          <h3>{mode === 'create' ? 'Nowe zgłoszenie' : 'Edycja zgłoszenia'}</h3>
          <button className="btn secondary sm" type="button" onClick={onClose}>
            Zamknij
          </button>
        </div>

        <div>
          <label className="field-label">Tytuł</label>
          <input
            className="input"
            value={title}
            onChange={(e) => onChangeTitle(e.target.value)}
            required
          />
        </div>

        <div className="form-grid">
          <div>
            <label className="field-label">Zespół</label>
            <select className="select" value={team} onChange={(e) => onChangeTeam(e.target.value)}>
              {TEAMS.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label">Priorytet</label>
            <select
              className="select"
              value={priority}
              onChange={(e) => onChangePriority(e.target.value as 'low' | 'medium' | 'high')}
            >
              <option value="low">low</option>
              <option value="medium">medium</option>
              <option value="high">high</option>
            </select>
          </div>

          {mode === 'edit' && isAdmin && (
            <div>
              <label className="field-label">Status</label>
              <select
                className="select"
                value={status}
                onChange={(e) => onChangeStatus(e.target.value as 'open' | 'in_progress' | 'resolved')}
              >
                <option value="open">open</option>
                <option value="in_progress">in_progress</option>
                <option value="resolved">resolved</option>
              </select>
            </div>
          )}
        </div>

        <div>
          <label className="field-label">Opis</label>
          <textarea
            className="textarea"
            value={description}
            onChange={(e) => onChangeDescription(e.target.value)}
            required
          />
        </div>

        <div className="actions-row" style={{ justifyContent: 'flex-end' }}>
          <button className="btn secondary" type="button" onClick={onClose}>
            Anuluj
          </button>
          <button className="btn" type="submit">
            Zapisz
          </button>
        </div>
      </form>
    </div>
  )
}
