import { useEffect, useState } from 'react'
import { API_BASE, buildAuthHeaders } from './api/client'
import { Sidebar } from './components/layout/Sidebar'
import { Topbar } from './components/layout/Topbar'
import { AuthScreen } from './features/auth/AuthScreen'
import { ChatSection } from './features/chat/ChatSection'
import { DocumentsSection } from './features/documents/DocumentsSection'
import { LogsSection } from './features/logs/LogsSection'
import { TeamChatSection } from './features/team_chat/TeamChatSection'
import { TicketsSection } from './features/tickets/TicketsSection'
import { UsersSection } from './features/users/UsersSection'
import {
  ChatMessage,
  DocumentInfo,
  QueryLogInfo,
  Tab,
  TeamChatTarget,
  Theme,
  TicketInfo,
  UnreadSummary,
  UserInfo,
} from './types'

// glowny komponent aplikacji spinajacy logowanie, motyw oraz poszczegolne widoki
export default function App() {
  // motyw ciemny albo jasny zapisywany w pamieci przegladarki
  const [theme, setTheme] = useState<Theme>(() => {
    const zapisany = localStorage.getItem('op_theme')
    return zapisany === 'light' ? 'light' : 'dark'
  })

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('op_theme', theme)
  }, [theme])

  const toggleTheme = () => {
    setTheme(theme === 'dark' ? 'light' : 'dark')
  }

  // dane zalogowanego uzytkownika i token sesji
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('op_token'))
  const [user, setUser] = useState<UserInfo | null>(() => {
    const zapisanyUser = localStorage.getItem('op_user')
    return zapisanyUser ? (JSON.parse(zapisanyUser) as UserInfo) : null
  })
  const [authChecking, setAuthChecking] = useState<boolean>(() => Boolean(localStorage.getItem('op_token')))

  // aktywna zakladka i historia biezacej rozmowy na czacie
  const [tab, setTab] = useState<Tab>('chat')
  const [sessionId, setSessionId] = useState(() => 'sess-' + Math.random().toString(36).slice(2, 10))
  const [chatCategory, setChatCategory] = useState<string>('all')
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content:
        'Witaj w OfficePulse AI. Zadaj pytanie dotyczące dokumentacji firmowej lub wybierz przykładowe pytanie powyżej.',
    },
  ])
  const [suggestedPrompts, setSuggestedPrompts] = useState<string[]>([])

  // listy danych pobierane z backendu
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [tickets, setTickets] = useState<TicketInfo[]>([])
  const [usersList, setUsersList] = useState<UserInfo[]>([])
  const [logs, setLogs] = useState<QueryLogInfo[]>([])
  const [unreadTeam, setUnreadTeam] = useState<UnreadSummary>({
    total_unread: 0,
    direct_unread: {},
    channel_unread: {},
    latest_messages: [],
  })
  const [dismissedNotifId, setDismissedNotifId] = useState<string | null>(null)
  const [teamChatTarget, setTeamChatTarget] = useState<TeamChatTarget | null>(null)

  const logout = () => {
    localStorage.removeItem('op_token')
    localStorage.removeItem('op_user')
    setToken(null)
    setUser(null)
    setAuthChecking(false)
    setUnreadTeam({ total_unread: 0, direct_unread: {}, channel_unread: {}, latest_messages: [] })
    setDismissedNotifId(null)
    setTeamChatTarget(null)
    document.title = 'OfficePulse AI'
  }

  const handleAuthenticated = (nowyToken: string, zalogowanyUser: UserInfo) => {
    localStorage.setItem('op_token', nowyToken)
    localStorage.setItem('op_user', JSON.stringify(zalogowanyUser))
    setToken(nowyToken)
    setUser(zalogowanyUser)
    setTab('chat')
  }

  const handleAddChatMessage = (nowaWiadomosc: ChatMessage) => {
    setMessages((poprzednie) => [...poprzednie, nowaWiadomosc])
  }

  // resetuje pamiec rozmowy (nowy identyfikator sesji i czysta lista wiadomosci)
  const handleResetChatSession = () => {
    setSessionId('sess-' + Math.random().toString(36).slice(2, 10))
    setMessages([
      {
        id: 'welcome-' + Date.now(),
        role: 'assistant',
        content:
          'Rozpoczęto nową rozmowę. Zadaj pytanie dotyczące dokumentacji firmowej lub wybierz przykładowe pytanie powyżej.',
      },
    ])
  }

  // przy starcie sprawdzamy czy zapisany w przegladarce token jest nadal wazny
  useEffect(() => {
    if (!token) {
      setAuthChecking(false)
      return
    }

    async function sprawdzSesje() {
      try {
        const res = await fetch(`${API_BASE}/auth/me`, {
          headers: buildAuthHeaders(token),
        })
        if (!res.ok) {
          logout()
          return
        }
        const daneUsera: UserInfo = await res.json()
        setUser(daneUsera)
        localStorage.setItem('op_user', JSON.stringify(daneUsera))
        setAuthChecking(false)
      } catch {
        setAuthChecking(false)
      }
    }

    void sprawdzSesje()
  }, [token])

  // funkcje pobierajace dane do poszczeglnych zakladek z API
  const fetchDocuments = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/documents`, { headers: buildAuthHeaders(token) })
      if (res.ok) setDocuments(await res.json())
    } catch {
      // ignorujemy blad sieci przy odswiezaniu w tle
    }
  }

  const fetchTickets = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/tickets`, { headers: buildAuthHeaders(token) })
      if (res.ok) setTickets(await res.json())
    } catch {
      // ignorujemy blad sieci
    }
  }

  const fetchUsers = async () => {
    if (!token || user?.role !== 'admin') return
    try {
      const res = await fetch(`${API_BASE}/users`, { headers: buildAuthHeaders(token) })
      if (res.ok) setUsersList(await res.json())
    } catch {
      // ignorujemy blad sieci
    }
  }

  const fetchLogs = async () => {
    if (!token || (user?.role !== 'admin' && user?.role !== 'hr')) return
    try {
      const res = await fetch(`${API_BASE}/logs`, { headers: buildAuthHeaders(token) })
      if (res.ok) setLogs(await res.json())
    } catch {
      // ignorujemy blad sieci
    }
  }

  const fetchUnreadTeam = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/team-chat/unread`, {
        headers: buildAuthHeaders(token),
      })
      if (res.ok) {
        setUnreadTeam(await res.json())
      }
    } catch {
      // ignorujemy blad sieci
    }
  }

  const fetchSuggestions = async (categoryOverride?: string) => {
    if (!token) return
    const aktywnaKategoria = categoryOverride !== undefined ? categoryOverride : chatCategory
    const queryKategoria =
      aktywnaKategoria && aktywnaKategoria !== 'all'
        ? `&category=${encodeURIComponent(aktywnaKategoria)}`
        : ''
    try {
      const res = await fetch(`${API_BASE}/chat/suggestions?limit=4${queryKategoria}`, {
        headers: buildAuthHeaders(token),
      })
      if (res.ok) {
        setSuggestedPrompts(await res.json())
        return
      }
    } catch {
      // jesli nie uda sie pobrac z backendu to losujemy lokalnie nizej
    }

    const pula: string[] = []
    for (const d of documents) {
      if (aktywnaKategoria === 'all' || d.category === aktywnaKategoria) {
        pula.push(`Jakie informacje zawiera dokument „${d.title}”?`)
      }
    }
    for (const t of tickets) {
      pula.push(`Czy w bazie wiedzy opisano temat zgłoszenia: „${t.title}”?`)
    }
    pula.sort(() => Math.random() - 0.5)
    setSuggestedPrompts(pula.slice(0, 4))
  }

  // pobieramy podstawowe dane zaraz po zalogowaniu
  useEffect(() => {
    if (token && user) {
      void fetchDocuments()
      void fetchTickets()
      void fetchSuggestions()
      void fetchUnreadTeam()
      if (user.role === 'admin') {
        void fetchUsers()
      }
      if (user.role === 'admin' || user.role === 'hr') {
        void fetchLogs()
      }
    }
  }, [token, user?.role])

  // aktualizacja tytulu karty przegladarki gdy pojawia sie nieprzeczytane wiadomosci
  useEffect(() => {
    if (unreadTeam.total_unread > 0) {
      document.title = `(${unreadTeam.total_unread}) OfficePulse AI`
    } else {
      document.title = 'OfficePulse AI'
    }
  }, [unreadTeam.total_unread])

  // czestsze sprawdzanie powiadomien o nieprzeczytanych wiadomosciach (co 5 sekund)
  useEffect(() => {
    if (!token || !user) return

    const timerNotif = window.setInterval(() => {
      void fetchUnreadTeam()
    }, 5000)

    return () => window.clearInterval(timerNotif)
  }, [token, user?.username])

  // cykliczne odswiezanie danych w tle co 15 sekund, zeby strona i liczniki byly stale aktualne
  useEffect(() => {
    if (!token || !user) return

    const timer = window.setInterval(() => {
      void fetchDocuments()
      void fetchTickets()
      if (user.role === 'admin') {
        void fetchUsers()
      }
      if (user.role === 'admin' || user.role === 'hr') {
        void fetchLogs()
      }
    }, 15000)

    return () => window.clearInterval(timer)
  }, [token, user?.role])

  // pomocnicze funkcje odswiezajace jednoczesnie liste oraz propozycje pytan do czatu po kazdej zmianie CRUD
  const refreshDocumentsAndSuggestions = async () => {
    await fetchDocuments()
    await fetchSuggestions()
  }

  const refreshTicketsAndSuggestions = async () => {
    await fetchTickets()
    await fetchSuggestions()
  }

  const handleSelectTab = (wybranaZakladka: Tab) => {
    setTab(wybranaZakladka)
    if (wybranaZakladka === 'chat') {
      void fetchDocuments()
      void fetchTickets()
      void fetchSuggestions()
    }
    if (wybranaZakladka === 'documents') void fetchDocuments()
    if (wybranaZakladka === 'tickets') void fetchTickets()
    if (wybranaZakladka === 'team_chat') void fetchUnreadTeam()
    if (wybranaZakladka === 'users') void fetchUsers()
    if (wybranaZakladka === 'logs') void fetchLogs()
  }

  // otwarcie czatu zespolu bezposrednio na rozmowie z powiadomienia
  const handleOpenNotification = () => {
    const najnowsza = unreadTeam.latest_messages[0]
    if (najnowsza) {
      if (najnowsza.recipient_username !== null) {
        setTeamChatTarget({ mode: 'direct', username: najnowsza.sender_username })
      } else {
        setTeamChatTarget({ mode: 'channel', channel: najnowsza.channel })
      }
      setDismissedNotifId(najnowsza.id)
    }
    setTab('team_chat')
  }

  if (authChecking) {
    return (
      <div className="login-wrapper">
        <div>Ładowanie...</div>
      </div>
    )
  }

  // jesli nikt nie jest zalogowany pokazujemy formularz logowania i rejestracji
  if (!token || !user) {
    return (
      <AuthScreen
        theme={theme}
        onToggleTheme={toggleTheme}
        onAuthenticated={handleAuthenticated}
      />
    )
  }

  return (
    <div className="layout">
      <Sidebar
        user={user}
        tab={tab}
        counts={{
          documents: documents.length,
          tickets: tickets.length,
          users: usersList.length,
          logs: logs.length,
          unreadTeamMessages: unreadTeam.total_unread,
        }}
        onSelectTab={handleSelectTab}
        onLogout={logout}
      />

      <main className="main">
        <Topbar tab={tab} theme={theme} onToggleTheme={toggleTheme} />

        {tab !== 'team_chat' &&
          unreadTeam.total_unread > 0 &&
          unreadTeam.latest_messages.length > 0 &&
          dismissedNotifId !== unreadTeam.latest_messages[0].id && (
            <div className="notification-bar">
              <div>
                <strong>
                  Nowa wiadomość ({unreadTeam.total_unread} nieprzeczytanych):
                </strong>{' '}
                {unreadTeam.latest_messages[0].sender_name} (@
                {unreadTeam.latest_messages[0].sender_username})
                {unreadTeam.latest_messages[0].recipient_username === null
                  ? ` na #${unreadTeam.latest_messages[0].channel}`
                  : ' (prywatna)'}
                : „
                {unreadTeam.latest_messages[0].content.length > 80
                  ? unreadTeam.latest_messages[0].content.slice(0, 80) + '...'
                  : unreadTeam.latest_messages[0].content}
                ”
              </div>
              <div className="actions-row">
                <button className="btn sm" type="button" onClick={handleOpenNotification}>
                  Otwórz czat
                </button>
                <button
                  className="btn secondary sm"
                  type="button"
                  onClick={() => setDismissedNotifId(unreadTeam.latest_messages[0].id)}
                >
                  Ukryj
                </button>
              </div>
            </div>
          )}

        {tab === 'chat' && (
          <ChatSection
            token={token}
            user={user}
            sessionId={sessionId}
            category={chatCategory}
            onChangeCategory={(kat) => {
              setChatCategory(kat)
              void fetchSuggestions(kat)
            }}
            onResetSession={handleResetChatSession}
            messages={messages}
            onAddMessage={handleAddChatMessage}
            suggestedPrompts={suggestedPrompts}
            onRefreshSuggestions={() => void fetchSuggestions()}
            onAfterChat={() => {
              if (user.role === 'admin' || user.role === 'hr') {
                void fetchLogs()
              }
            }}
            onTicketCreated={async () => {
              await refreshTicketsAndSuggestions()
              setTab('tickets')
            }}
            onUnauthorized={logout}
          />
        )}

        {tab === 'team_chat' && (
          <TeamChatSection
            token={token}
            user={user}
            unread={unreadTeam}
            initialTarget={teamChatTarget}
            onClearTarget={() => setTeamChatTarget(null)}
            onUnreadChanged={fetchUnreadTeam}
          />
        )}

        {tab === 'documents' && (
          <DocumentsSection
            token={token}
            user={user}
            documents={documents}
            onRefresh={refreshDocumentsAndSuggestions}
          />
        )}

        {tab === 'tickets' && (
          <TicketsSection
            token={token}
            user={user}
            sessionId={sessionId}
            tickets={tickets}
            onRefresh={refreshTicketsAndSuggestions}
          />
        )}

        {tab === 'users' && user.role === 'admin' && (
          <UsersSection
            token={token}
            currentUser={user}
            users={usersList}
            onRefresh={fetchUsers}
          />
        )}

        {tab === 'logs' && (user.role === 'admin' || user.role === 'hr') && (
          <LogsSection token={token} logs={logs} onRefresh={fetchLogs} />
        )}
      </main>
    </div>
  )
}
