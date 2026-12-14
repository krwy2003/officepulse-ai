import { FormEvent, useEffect, useRef, useState } from 'react'
import { API_BASE, buildAuthHeaders } from '../../api/client'
import {
  ColleagueInfo,
  TEAM_CHANNELS,
  TeamChatTarget,
  TeamMessageInfo,
  UnreadSummary,
  UserInfo,
} from '../../types'

interface TeamChatSectionProps {
  token: string
  user: UserInfo
  unread: UnreadSummary
  initialTarget: TeamChatTarget | null
  onClearTarget: () => void
  onUnreadChanged: () => Promise<void>
}

// pomocnicza funkcja pobierajaca liczbe nieprzeczytanych ze slownika bez wzgledu na wielkosc liter
function pobierzLiczbeNieprzeczytanych(mapa: Record<string, number>, klucz: string): number {
  const szukany = klucz.toLowerCase()
  for (const [k, v] of Object.entries(mapa)) {
    if (k.toLowerCase() === szukany) {
      return v
    }
  }
  return 0
}

// wewnetrzny czat pomiedzy pracownikami: kanaly dzialowe, wiadomosci 1-na-1, powiadomienia i status Sent/Seen
export function TeamChatSection({
  token,
  user,
  unread,
  initialTarget,
  onClearTarget,
  onUnreadChanged,
}: TeamChatSectionProps) {
  const [mode, setMode] = useState<'channel' | 'direct'>('channel')
  const [activeChannel, setActiveChannel] = useState<string>(TEAM_CHANNELS[0])
  const [activeColleague, setActiveColleague] = useState<ColleagueInfo | null>(null)

  const [colleagues, setColleagues] = useState<ColleagueInfo[]>([])
  const [messages, setMessages] = useState<TeamMessageInfo[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  // pobranie listy pozostalych pracownikow do rozmow prywatnych
  const fetchColleagues = async () => {
    try {
      const res = await fetch(`${API_BASE}/team-chat/users`, {
        headers: buildAuthHeaders(token),
      })
      if (res.ok) {
        const lista: ColleagueInfo[] = await res.json()
        const bezMnie: ColleagueInfo[] = []
        for (const osoba of lista) {
          if (osoba.username.toLowerCase() !== user.username.toLowerCase()) {
            bezMnie.push(osoba)
          }
        }
        setColleagues(bezMnie)
      }
    } catch {
      // ignorujemy chwilowy blad sieci
    }
  }

  // oznaczenie wszystkich wiadomosci w aktualnie otwartej rozmowie jako odczytanych
  const markCurrentConversationRead = async (
    currentMode: 'channel' | 'direct',
    kanal: string,
    rozmowca: ColleagueInfo | null,
  ) => {
    try {
      const body =
        currentMode === 'direct' && rozmowca
          ? { direct_with: rozmowca.username }
          : { channel: kanal }

      const res = await fetch(`${API_BASE}/team-chat/read`, {
        method: 'POST',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify(body),
      })
      if (res.ok) {
        const data = await res.json()
        if (data.marked_read > 0) {
          await onUnreadChanged()
        }
      }
    } catch {
      // ignorujemy chwilowy blad sieci
    }
  }

  // pobranie wiadomosci dla wybranego kanalu albo rozmowy 1-na-1
  const fetchMessages = async () => {
    let url = `${API_BASE}/team-chat/messages?channel=${encodeURIComponent(activeChannel)}`
    if (mode === 'direct' && activeColleague) {
      url = `${API_BASE}/team-chat/messages?direct_with=${encodeURIComponent(activeColleague.username)}`
    }

    try {
      const res = await fetch(url, {
        headers: buildAuthHeaders(token),
      })
      if (res.ok) {
        const lista: TeamMessageInfo[] = await res.json()
        setMessages(lista)
        setErrorMsg('')
        // skoro uzytkownik ma otwarta ta rozmowe, oznaczamy przychodzace wiadomosci jako odczytane (Seen)
        await markCurrentConversationRead(mode, activeChannel, activeColleague)
      }
    } catch {
      setErrorMsg('Nie udało się odświeżyć wiadomości.')
    }
  }

  useEffect(() => {
    void fetchColleagues()
  }, [token])

  // przejscie od razu do konkretnej rozmowy po kliknieciu w pasek powiadomienia
  useEffect(() => {
    if (!initialTarget) return

    if (initialTarget.mode === 'channel') {
      setMode('channel')
      setActiveChannel(initialTarget.channel)
      setActiveColleague(null)
      onClearTarget()
      return
    }

    if (initialTarget.mode === 'direct') {
      let znaleziony: ColleagueInfo | null = null
      for (const osoba of colleagues) {
        if (osoba.username.toLowerCase() === initialTarget.username.toLowerCase()) {
          znaleziony = osoba
          break
        }
      }
      if (znaleziony) {
        setMode('direct')
        setActiveColleague(znaleziony)
        onClearTarget()
      } else if (colleagues.length > 0) {
        setMode('direct')
        setActiveColleague({
          username: initialTarget.username,
          full_name: initialTarget.username,
          department: '',
          role: 'employee',
        })
        onClearTarget()
      }
    }
  }, [initialTarget, colleagues])

  useEffect(() => {
    void fetchMessages()
    // co 4 sekundy sprawdzamy nowe wiadomosci oraz aktualizacje statusu Sent -> Seen
    const timer = window.setInterval(() => {
      void fetchMessages()
    }, 4000)
    return () => window.clearInterval(timer)
  }, [token, mode, activeChannel, activeColleague?.username])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length])

  const selectChannel = (channelName: string) => {
    setMode('channel')
    setActiveChannel(channelName)
    setActiveColleague(null)
  }

  const selectColleague = (osoba: ColleagueInfo) => {
    setMode('direct')
    setActiveColleague(osoba)
  }

  // wyslanie nowej wiadomosci do kanalu albo bezposrednio do pracownika
  const handleSend = async (e: FormEvent) => {
    e.preventDefault()
    const tekst = input.trim()
    if (!tekst || sending) return

    setSending(true)
    setErrorMsg('')
    try {
      const payload =
        mode === 'direct' && activeColleague
          ? { recipient_username: activeColleague.username, content: tekst }
          : { channel: activeChannel, content: tekst }

      const res = await fetch(`${API_BASE}/team-chat/messages`, {
        method: 'POST',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify(payload),
      })
      if (res.ok) {
        setInput('')
        await fetchMessages()
      } else {
        const data = await res.json().catch(() => ({}))
        setErrorMsg(data.detail || 'Nie udało się wysłać wiadomości.')
      }
    } catch {
      setErrorMsg('Błąd połączenia z serwerem.')
    } finally {
      setSending(false)
    }
  }

  // usuwanie wlasnej wiadomosci (lub dowolnej przez administratora)
  const handleDelete = async (messageId: string) => {
    const res = await fetch(`${API_BASE}/team-chat/messages/${messageId}`, {
      method: 'DELETE',
      headers: buildAuthHeaders(token),
    })
    if (res.ok) {
      await fetchMessages()
      await onUnreadChanged()
    }
  }

  // formatowanie etykiety statusu Sent / Seen (jak na X/Twitter) dla wlasnych wiadomosci
  const zbudujStatusOdczytu = (m: TeamMessageInfo) => {
    if (m.recipient_username !== null) {
      if (m.is_read) {
        const godzina = m.read_at
          ? new Date(m.read_at).toLocaleTimeString('pl-PL', { hour: '2-digit', minute: '2-digit' })
          : ''
        return {
          tekst: godzina ? `Seen · ${godzina}` : 'Seen',
          podpowiedz: `Odczytano przez @${m.recipient_username}`,
          odczytana: true,
        }
      }
      return {
        tekst: 'Sent',
        podpowiedz: `Wysłano do @${m.recipient_username} (nieodczytano)`,
        odczytana: false,
      }
    }

    if (m.is_read && m.seen_by.length > 0) {
      return {
        tekst: m.seen_by.length === 1 ? `Seen (${m.seen_by[0]})` : `Seen (${m.seen_by.length})`,
        podpowiedz: `Odczytali: ${m.seen_by.join(', ')}`,
        odczytana: true,
      }
    }
    return {
      tekst: 'Sent',
      podpowiedz: 'Wysłano na kanał (nikt jeszcze nie odczytał)',
      odczytana: false,
    }
  }

  const naglowekRozmowy =
    mode === 'direct' && activeColleague
      ? `Rozmowa z: ${activeColleague.full_name} (@${activeColleague.username}${
          activeColleague.department ? ' | ' + activeColleague.department : ''
        })`
      : `Kanał: #${activeChannel}`

  return (
    <div className="team-chat-layout">
      <div className="team-chat-sidebar">
        <div className="field-label">Kanały działowe</div>
        {TEAM_CHANNELS.map((ch) => {
          const ileNowych = pobierzLiczbeNieprzeczytanych(unread.channel_unread, ch)
          return (
            <button
              key={ch}
              type="button"
              className={`nav-btn ${mode === 'channel' && activeChannel === ch ? 'active' : ''}`}
              onClick={() => selectChannel(ch)}
            >
              #{ch}
              {ileNowych > 0 && <span className="unread-badge">{ileNowych}</span>}
            </button>
          )
        })}

        <div className="field-label" style={{ marginTop: 12 }}>
          Wiadomości prywatne
        </div>
        {colleagues.length === 0 ? (
          <div className="msg-info">Brak innych użytkowników.</div>
        ) : (
          colleagues.map((osoba) => {
            const ileNowych = pobierzLiczbeNieprzeczytanych(unread.direct_unread, osoba.username)
            return (
              <button
                key={osoba.username}
                type="button"
                className={`nav-btn ${
                  mode === 'direct' && activeColleague?.username === osoba.username ? 'active' : ''
                }`}
                onClick={() => selectColleague(osoba)}
              >
                {osoba.full_name} ({osoba.username})
                {ileNowych > 0 && <span className="unread-badge">{ileNowych}</span>}
              </button>
            )
          })
        )}
      </div>

      <div className="team-chat-main">
        <div className="section-header" style={{ marginBottom: 8 }}>
          <strong>{naglowekRozmowy}</strong>
          <button className="btn secondary sm" type="button" onClick={() => void fetchMessages()}>
            Odśwież
          </button>
        </div>

        {errorMsg !== '' && <div className="error-box">{errorMsg}</div>}

        <div className="messages">
          {messages.length === 0 ? (
            <div className="msg-info">Brak wiadomości w tej rozmowie. Napisz pierwszą wiadomość!</div>
          ) : (
            messages.map((m) => {
              const moja = m.sender_username.toLowerCase() === user.username.toLowerCase()
              const czyMozeUsunac = moja || user.role === 'admin'
              const status = moja ? zbudujStatusOdczytu(m) : null
              return (
                <div key={m.id} className={`msg ${moja ? 'user' : 'assistant'}`}>
                  <div className="section-header" style={{ marginBottom: 4 }}>
                    <div className="msg-info">
                      <strong>{m.sender_name}</strong> (@{m.sender_username}) |{' '}
                      {new Date(m.created_at).toLocaleString('pl-PL')}
                    </div>
                    {czyMozeUsunac && (
                      <button
                        className="btn secondary sm"
                        type="button"
                        onClick={() => void handleDelete(m.id)}
                      >
                        Usuń
                      </button>
                    )}
                  </div>
                  <div className="msg-content">{m.content}</div>
                  {status && (
                    <div
                      className={`msg-status ${status.odczytana ? 'seen' : ''}`}
                      title={status.podpowiedz}
                    >
                      {status.tekst}
                    </div>
                  )}
                </div>
              )
            })
          )}
          <div ref={bottomRef} />
        </div>

        <form className="chat-form" onSubmit={(e) => void handleSend(e)}>
          <input
            className="input"
            placeholder={
              mode === 'direct' && activeColleague
                ? `Napisz wiadomość do ${activeColleague.full_name}...`
                : `Napisz wiadomość na kanale #${activeChannel}...`
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending}
          />
          <button className="btn" type="submit" disabled={sending || !input.trim()}>
            Wyślij
          </button>
        </form>
      </div>
    </div>
  )
}
