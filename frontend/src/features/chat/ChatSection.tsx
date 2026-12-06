import { useState } from 'react'
import { API_BASE, buildAuthHeaders } from '../../api/client'
import { ChatMessage, UserInfo } from '../../types'

interface ChatSectionProps {
  token: string
  user: UserInfo
  sessionId: string
  messages: ChatMessage[]
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>
  suggestedPrompts: string[]
  onRefreshSuggestions: () => void
  onTicketCreated: () => void
  onUnauthorized: () => void
}

export function ChatSection({
  token,
  user,
  sessionId,
  messages,
  setMessages,
  suggestedPrompts,
  onRefreshSuggestions,
  onTicketCreated,
  onUnauthorized,
}: ChatSectionProps) {
  const [query, setQuery] = useState('')
  const [sending, setSending] = useState(false)

  const sendChat = async (textToSend: string) => {
    const trimmed = textToSend.trim()
    if (!trimmed || sending) return

    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: 'user', content: trimmed }])
    setQuery('')
    setSending(true)

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify({ query: trimmed, session_id: sessionId }),
      })
      if (res.status === 401) {
        onUnauthorized()
        return
      }
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: data.answer,
          sources: data.sources,
          missing_knowledge: data.missing_knowledge,
          support_suggestion: data.support_suggestion,
          originalQuery: trimmed,
        },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: 'Błąd połączenia z serwerem API.',
        },
      ])
    } finally {
      setSending(false)
    }
  }

  const handleCreateTicketFromChat = async (msg: ChatMessage) => {
    if (!msg.support_suggestion) return
    const res = await fetch(`${API_BASE}/tickets`, {
      method: 'POST',
      headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
      body: JSON.stringify({
        session_id: sessionId,
        title: `Brak w bazie wiedzy: ${(msg.originalQuery || 'Zapytanie').slice(0, 80)}`,
        description: msg.originalQuery || msg.content,
        target_team: msg.support_suggestion.recommended_team,
        priority: 'medium',
      }),
    })
    if (res.ok) {
      onTicketCreated()
    }
  }

  return (
    <>
      <div className="content">
        {suggestedPrompts.length > 0 && (
          <div className="chips">
            {suggestedPrompts.map((p) => (
              <button key={p} className="chip" onClick={() => void sendChat(p)}>
                {p}
              </button>
            ))}
            <button type="button" className="btn secondary sm" onClick={onRefreshSuggestions}>
              Losuj
            </button>
          </div>
        )}

        <div className="messages">
          {messages.map((m) => (
            <div key={m.id} className={`msg ${m.role}`}>
              <div className="msg-author">
                {m.role === 'assistant' ? 'OfficePulse AI' : user.username}
              </div>
              <div>{m.content}</div>

              {m.sources && m.sources.length > 0 && (
                <div className="sources">
                  <div>Źródła:</div>
                  {m.sources.map((s) => (
                    <div key={s.chunk_id}>
                      {s.document_title} ({s.source_path}) — {(s.similarity * 100).toFixed(0)}%
                    </div>
                  ))}
                </div>
              )}

              {m.missing_knowledge && m.support_suggestion && (
                <div className="ticket-banner">
                  <span>Sugerowany zespół: {m.support_suggestion.recommended_team}</span>
                  <button className="btn sm" onClick={() => void handleCreateTicketFromChat(m)}>
                    Utwórz zgłoszenie
                  </button>
                </div>
              )}
            </div>
          ))}
          {sending && <div className="msg assistant">Generowanie odpowiedzi...</div>}
        </div>
      </div>

      <form
        className="chat-form"
        onSubmit={(e) => {
          e.preventDefault()
          void sendChat(query)
        }}
      >
        <input
          className="input"
          placeholder="Wpisz pytanie..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button className="btn" type="submit" disabled={sending || !query.trim()}>
          Wyślij
        </button>
      </form>
    </>
  )
}
