import { FormEvent, useState } from 'react'
import { API_BASE, buildAuthHeaders } from '../../api/client'
import { ChatMessage, UserInfo } from '../../types'

interface ChatSectionProps {
  token: string
  user: UserInfo
  sessionId: string
  messages: ChatMessage[]
  onAddMessage: (msg: ChatMessage) => void
  suggestedPrompts: string[]
  onRefreshSuggestions: () => void
  onAfterChat: () => void
  onTicketCreated: () => void
  onUnauthorized: () => void
}

// widok czatu z asystentem AI oraz losowymi propozycjami pytan
export function ChatSection({
  token,
  user,
  sessionId,
  messages,
  onAddMessage,
  suggestedPrompts,
  onRefreshSuggestions,
  onAfterChat,
  onTicketCreated,
  onUnauthorized,
}: ChatSectionProps) {
  const [query, setQuery] = useState('')
  const [sending, setSending] = useState(false)

  // wysylamy pytanie uzytkownika do endpointu /api/chat i dopisujemy odpowiedz do listy
  const sendChat = async (tekstPytania: string) => {
    const czystePytanie = tekstPytanieStrip(tekstPytania)
    if (czystePytanie === '' || sending) {
      return
    }

    onAddMessage({
      id: 'u-' + Date.now(),
      role: 'user',
      content: czystePytanie,
    })

    setQuery('')
    setSending(true)

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify({ query: czystePytanie, session_id: sessionId }),
      })

      if (res.status === 401) {
        onUnauthorized()
        return
      }

      if (!res.ok) {
        onAddMessage({
          id: 'err-' + Date.now(),
          role: 'assistant',
          content: 'Wystąpił błąd podczas pobierania odpowiedzi z serwera.',
        })
        return
      }

      const data = await res.json()
      onAddMessage({
        id: 'a-' + Date.now(),
        role: 'assistant',
        content: data.answer,
        sources: data.sources,
        missing_knowledge: data.missing_knowledge,
        support_suggestion: data.support_suggestion,
        originalQuery: czystePytanie,
      })
      // po otrzymaniu odpowiedzi odswiezamy dane w aplikacji (np. licznik logow zapytan)
      onAfterChat()
    } catch {
      onAddMessage({
        id: 'err-' + Date.now(),
        role: 'assistant',
        content: 'Błąd połączenia z serwerem API.',
      })
    } finally {
      setSending(false)
    }
  }

  const tekstPytanieStrip = (tekst: string) => {
    return tekst.trim()
  }

  const handleFormSubmit = (e: FormEvent) => {
    e.preventDefault()
    void sendChat(query)
  }

  // gdy w bazie nie ma wiedzy mozemy jednym kliknieciem utworzyc zgloszenie do odpowiedniego dzialu
  const handleCreateTicketFromChat = async (msg: ChatMessage) => {
    if (!msg.support_suggestion) return

    const tekstPytania = msg.originalQuery || msg.content
    const skroconyTytul = 'Brak w bazie wiedzy: ' + tekstPytania.slice(0, 80)

    const res = await fetch(`${API_BASE}/tickets`, {
      method: 'POST',
      headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
      body: JSON.stringify({
        session_id: sessionId,
        title: skroconyTytul,
        description: tekstPytania,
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
        {/* losowe propozycje pytan wygenerowane z bazy wiedzy i zgloszen */}
        {suggestedPrompts.length > 0 && (
          <div className="chips">
            {suggestedPrompts.map((propozycja) => (
              <button key={propozycja} className="chip" onClick={() => void sendChat(propozycja)}>
                {propozycja}
              </button>
            ))}
            <button type="button" className="btn secondary sm" onClick={onRefreshSuggestions}>
              Losuj
            </button>
          </div>
        )}

        {/* lista wiadomosci w obecnej rozmowie */}
        <div className="messages">
          {messages.map((m) => (
            <div key={m.id} className={m.role === 'user' ? 'msg user' : 'msg assistant'}>
              <div className="msg-author">
                {m.role === 'assistant' ? 'OfficePulse AI' : user.username}
              </div>
              <div>{m.content}</div>

              {m.sources && m.sources.length > 0 && (
                <div className="sources">
                  <div>Źródła:</div>
                  {m.sources.map((s) => (
                    <div key={s.chunk_id}>
                      {s.document_title} ({s.source_path}) — {Math.round(s.similarity * 100)}%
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

          {sending && (
            <div className="msg assistant">
              Analizowanie pytania przez model AI (przy pierwszym uruchomieniu pobieranie modelu może potrwać chwilę)...
            </div>
          )}
        </div>
      </div>

      {/* dolny formularz wpisywania nowego pytania */}
      <form className="chat-form" onSubmit={handleFormSubmit}>
        <input
          className="input"
          placeholder="Wpisz pytanie..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button className="btn" type="submit" disabled={sending || query.trim() === ''}>
          Wyślij
        </button>
      </form>
    </>
  )
}
