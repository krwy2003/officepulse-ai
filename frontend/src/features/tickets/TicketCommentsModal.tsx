import { FormEvent, useEffect, useState } from 'react'
import { API_BASE, buildAuthHeaders } from '../../api/client'
import { TicketCommentInfo, TicketInfo, UserInfo } from '../../types'

interface TicketCommentsModalProps {
  token: string
  user: UserInfo
  ticket: TicketInfo
  onCommentChanged: () => Promise<void>
  onClose: () => void
}

// okienko z watkiem komentarzy pod wybranym zgloszeniem
export function TicketCommentsModal({
  token,
  user,
  ticket,
  onCommentChanged,
  onClose,
}: TicketCommentsModalProps) {
  const [comments, setComments] = useState<TicketCommentInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [content, setContent] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')

  const pobierzKomentarze = async () => {
    try {
      const res = await fetch(`${API_BASE}/tickets/${ticket.id}/comments`, {
        headers: buildAuthHeaders(token),
      })
      if (res.ok) {
        setComments(await res.json())
      }
    } catch {
      setErrorMsg('Nie udało się pobrać komentarzy.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void pobierzKomentarze()
  }, [ticket.id])

  // dodanie nowego komentarza w watku zgloszenia
  const handleAddComment = async (e: FormEvent) => {
    e.preventDefault()
    const tekst = content.trim()
    if (!tekst || submitting) return

    setSubmitting(true)
    setErrorMsg('')
    try {
      const res = await fetch(`${API_BASE}/tickets/${ticket.id}/comments`, {
        method: 'POST',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify({ content: tekst }),
      })
      if (res.ok) {
        setContent('')
        await pobierzKomentarze()
        await onCommentChanged()
      } else {
        const data = await res.json().catch(() => ({}))
        setErrorMsg(data.detail || 'Nie udało się dodać komentarza.')
      }
    } catch {
      setErrorMsg('Błąd połączenia z serwerem.')
    } finally {
      setSubmitting(false)
    }
  }

  // usuniecie komentarza (moze usunac autor albo admin/hr)
  const handleDeleteComment = async (commentId: string) => {
    const res = await fetch(`${API_BASE}/tickets/${ticket.id}/comments/${commentId}`, {
      method: 'DELETE',
      headers: buildAuthHeaders(token),
    })
    if (res.ok) {
      await pobierzKomentarze()
      await onCommentChanged()
    }
  }

  const czyModerator = user.role === 'admin' || user.role === 'hr'

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="section-header" style={{ marginBottom: 0 }}>
          <h3>Wątek zgłoszenia: {ticket.title}</h3>
          <button className="btn secondary sm" type="button" onClick={onClose}>
            Zamknij
          </button>
        </div>

        <div className="msg-info">
          Zespół: {ticket.target_team} | Priorytet: {ticket.priority} | Status: {ticket.status} | Autor: {ticket.created_by}
        </div>

        <div className="pre-box" style={{ maxHeight: 110 }}>
          {ticket.description}
        </div>

        <div>
          <div className="field-label">Komentarze ({comments.length}):</div>
          {loading ? (
            <div className="msg-info">Ładowanie komentarzy...</div>
          ) : comments.length === 0 ? (
            <div className="msg-info">Brak komentarzy. Napisz pierwszą odpowiedź poniżej.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 260, overflowY: 'auto' }}>
              {comments.map((c) => {
                const czyMozeUsunac =
                  czyModerator || c.author_username.toLowerCase() === user.username.toLowerCase()
                return (
                  <div key={c.id} className="comment-item">
                    <div className="section-header" style={{ marginBottom: 4 }}>
                      <div className="msg-info">
                        <strong>{c.author_name}</strong> (@{c.author_username}, {c.author_role}) |{' '}
                        {new Date(c.created_at).toLocaleString('pl-PL')}
                      </div>
                      {czyMozeUsunac && (
                        <button
                          className="btn secondary sm"
                          type="button"
                          onClick={() => void handleDeleteComment(c.id)}
                        >
                          Usuń
                        </button>
                      )}
                    </div>
                    <div style={{ whiteSpace: 'pre-wrap' }}>{c.content}</div>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {errorMsg !== '' && <div className="error-box">{errorMsg}</div>}

        <form onSubmit={(e) => void handleAddComment(e)} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <label className="field-label">Dodaj komentarz</label>
          <textarea
            className="textarea"
            style={{ minHeight: 70 }}
            placeholder="Wpisz aktualizację, pytanie lub odpowiedź do zgłoszenia..."
            value={content}
            onChange={(e) => setContent(e.target.value)}
            required
          />
          <div className="actions-row" style={{ justifyContent: 'flex-end' }}>
            <button className="btn" type="submit" disabled={submitting || !content.trim()}>
              {submitting ? 'Wysyłanie...' : 'Dodaj komentarz'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
