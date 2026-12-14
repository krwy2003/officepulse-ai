import { FormEvent, useState } from 'react'
import { API_BASE, buildAuthHeaders } from '../../api/client'
import { TEAMS, TicketInfo, UserInfo } from '../../types'
import { TicketCommentsModal } from './TicketCommentsModal'
import { TicketModal } from './TicketModal'

interface TicketsSectionProps {
  token: string
  user: UserInfo
  sessionId: string
  tickets: TicketInfo[]
  onRefresh: () => Promise<void>
}

// sekcja zgloszen wsparcia z filtrowaniem statusu i operacjami CRUD
export function TicketsSection({ token, user, sessionId, tickets, onRefresh }: TicketsSectionProps) {
  const [ticketFilter, setTicketFilter] = useState<string>('all')
  const [commentsTicket, setCommentsTicket] = useState<TicketInfo | null>(null)
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null)
  const [editingTicketId, setEditingTicketId] = useState<string | null>(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [team, setTeam] = useState(TEAMS[0])
  const [priority, setPriority] = useState<'low' | 'medium' | 'high'>('medium')
  const [status, setStatus] = useState<'open' | 'in_progress' | 'resolved'>('open')

  const openCreateModal = () => {
    setModalMode('create')
    setEditingTicketId(null)
    setTitle('')
    setDescription('')
    setTeam(TEAMS[0])
    setPriority('medium')
    setStatus('open')
  }

  const openEditModal = (t: TicketInfo) => {
    setModalMode('edit')
    setEditingTicketId(t.id)
    setTitle(t.title)
    setDescription(t.description)
    setTeam(t.target_team)
    setPriority(t.priority)
    setStatus(t.status)
  }

  const czyMozeZarzadzacStatusami = user.role === 'admin' || user.role === 'hr'

  // zapis nowego lub zaktualizowanego zgloszenia
  const handleSaveModal = async (e: FormEvent) => {
    e.preventDefault()

    if (modalMode === 'create') {
      const res = await fetch(`${API_BASE}/tickets`, {
        method: 'POST',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          session_id: sessionId,
          title,
          description,
          target_team: team,
          priority,
        }),
      })
      if (res.ok) {
        setModalMode(null)
        await onRefresh()
      }
    } else if (modalMode === 'edit' && editingTicketId) {
      const dane: Record<string, string> = {
        title,
        description,
        target_team: team,
        priority,
      }
      if (czyMozeZarzadzacStatusami) {
        dane.status = status
      }

      const res = await fetch(`${API_BASE}/tickets/${editingTicketId}`, {
        method: 'PUT',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify(dane),
      })
      if (res.ok) {
        setModalMode(null)
        await onRefresh()
      }
    }
  }

  // szybka zmiana statusu z listy rozwijanej w tabeli (dla administratora lub HR)
  const handleQuickStatus = async (ticketId: string, nextStatus: string) => {
    if (!czyMozeZarzadzacStatusami) return
    const res = await fetch(`${API_BASE}/tickets/${ticketId}`, {
      method: 'PATCH',
      headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
      body: JSON.stringify({ status: nextStatus }),
    })
    if (res.ok) await onRefresh()
  }

  // usuwanie zgloszenia
  const handleDeleteTicket = async (t: TicketInfo) => {
    if (!window.confirm(`Usunąć zgłoszenie "${t.title}"?`)) return
    const res = await fetch(`${API_BASE}/tickets/${t.id}`, {
      method: 'DELETE',
      headers: buildAuthHeaders(token),
    })
    if (res.ok) await onRefresh()
  }

  // filtrowanie zgloszen po wybranym statusie
  const filteredTickets: TicketInfo[] = []
  for (const t of tickets) {
    if (ticketFilter === 'all' || t.status === ticketFilter) {
      filteredTickets.push(t)
    }
  }

  return (
    <div className="content">
      <div className="section-box">
        <div className="section-header">
          <h3>Lista zgłoszeń ({filteredTickets.length})</h3>
          <div className="actions-row">
            <select
              className="select"
              style={{ width: 160 }}
              value={ticketFilter}
              onChange={(e) => setTicketFilter(e.target.value)}
            >
              <option value="all">Wszystkie</option>
              <option value="open">open</option>
              <option value="in_progress">in_progress</option>
              <option value="resolved">resolved</option>
            </select>
            <button className="btn sm" onClick={openCreateModal}>
              Nowe zgłoszenie
            </button>
          </div>
        </div>

        {filteredTickets.length === 0 ? (
          <div className="msg-info">Brak zgłoszeń.</div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Tytuł i opis</th>
                <th>Zespół</th>
                <th>Priorytet</th>
                <th>Autor</th>
                <th>Status</th>
                <th>Akcje</th>
              </tr>
            </thead>
            <tbody>
              {filteredTickets.map((t) => {
                const czyMozeEdytowac =
                  czyMozeZarzadzacStatusami || t.created_by.toLowerCase() === user.username.toLowerCase()
                return (
                  <tr key={t.id}>
                    <td>
                      <div>{t.title}</div>
                      <div className="msg-info">{t.description}</div>
                    </td>
                    <td>{t.target_team}</td>
                    <td>{t.priority}</td>
                    <td>{t.created_by}</td>
                    <td>
                      {czyMozeZarzadzacStatusami ? (
                        <select
                          className="select"
                          value={t.status}
                          onChange={(e) => void handleQuickStatus(t.id, e.target.value)}
                          style={{ padding: '4px', fontSize: 12, width: 120 }}
                        >
                          <option value="open">open</option>
                          <option value="in_progress">in_progress</option>
                          <option value="resolved">resolved</option>
                        </select>
                      ) : (
                        t.status
                      )}
                    </td>
                    <td>
                      <div className="actions-row">
                        <button className="btn secondary sm" onClick={() => setCommentsTicket(t)}>
                          Komentarze ({t.comment_count})
                        </button>
                        {czyMozeEdytowac && (
                          <>
                            <button className="btn secondary sm" onClick={() => openEditModal(t)}>
                              Edytuj
                            </button>
                            <button className="btn secondary sm" onClick={() => void handleDeleteTicket(t)}>
                              Usuń
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      {commentsTicket && (
        <TicketCommentsModal
          token={token}
          user={user}
          ticket={commentsTicket}
          onCommentChanged={onRefresh}
          onClose={() => setCommentsTicket(null)}
        />
      )}

      {modalMode && (
        <TicketModal
          mode={modalMode}
          isAdmin={czyMozeZarzadzacStatusami}
          title={title}
          description={description}
          team={team}
          priority={priority}
          status={status}
          onChangeTitle={setTitle}
          onChangeDescription={setDescription}
          onChangeTeam={setTeam}
          onChangePriority={setPriority}
          onChangeStatus={setStatus}
          onSave={(e) => void handleSaveModal(e)}
          onClose={() => setModalMode(null)}
        />
      )}
    </div>
  )
}
