import { useEffect, useState } from 'react'
import { API_BASE, buildAuthHeaders } from './api/client'
import { Sidebar } from './components/layout/Sidebar'
import { Topbar } from './components/layout/Topbar'
import { AuthScreen } from './features/auth/AuthScreen'
import { ChatSection } from './features/chat/ChatSection'
import { DocumentsSection } from './features/documents/DocumentsSection'
import { LogsSection } from './features/logs/LogsSection'
import { TicketsSection } from './features/tickets/TicketsSection'
import { UsersSection } from './features/users/UsersSection'
import {
  ChatMessage,
  DocumentInfo,
  QueryLogInfo,
  Tab,
  Theme,
  TicketInfo,
  UserInfo,
} from './types'

export default function App() {
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = localStorage.getItem('op_theme')
    return saved === 'light' ? 'light' : 'dark'
  })

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('op_theme', theme)
  }, [theme])

  const toggleTheme = () => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))

  const [token, setToken] = useState<string | null>(() => localStorage.getItem('op_token'))
  const [user, setUser] = useState<UserInfo | null>(() => {
    const raw = localStorage.getItem('op_user')
    return raw ? (JSON.parse(raw) as UserInfo) : null
  })
  const [authChecking, setAuthChecking] = useState<boolean>(() => Boolean(localStorage.getItem('op_token')))

  const [tab, setTab] = useState<Tab>('chat')
  const [sessionId] = useState(() => `sess-${Math.random().toString(36).slice(2, 10)}`)
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content:
        'Witaj w OfficePulse AI. Zadaj pytanie dotyczące dokumentacji firmowej lub wybierz przykładowe pytanie powyżej.',
    },
  ])
  const [suggestedPrompts, setSuggestedPrompts] = useState<string[]>([])

  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [tickets, setTickets] = useState<TicketInfo[]>([])
  const [usersList, setUsersList] = useState<UserInfo[]>([])
  const [logs, setLogs] = useState<QueryLogInfo[]>([])

  const logout = () => {
    localStorage.removeItem('op_token')
    localStorage.removeItem('op_user')
    setToken(null)
    setUser(null)
    setAuthChecking(false)
  }

  const handleAuthenticated = (newToken: string, loggedUser: UserInfo) => {
    localStorage.setItem('op_token', newToken)
    localStorage.setItem('op_user', JSON.stringify(loggedUser))
    setToken(newToken)
    setUser(loggedUser)
    setTab('chat')
  }

  useEffect(() => {
    if (!token) {
      setAuthChecking(false)
      return
    }
    let cancelled = false
    ;(async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/me`, {
          headers: buildAuthHeaders(token),
        })
        if (!res.ok) {
          if (!cancelled) logout()
          return
        }
        const verified: UserInfo = await res.json()
        if (!cancelled) {
          setUser(verified)
          localStorage.setItem('op_user', JSON.stringify(verified))
          setAuthChecking(false)
        }
      } catch {
        if (!cancelled) setAuthChecking(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [token])

  const fetchDocuments = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/documents`, { headers: buildAuthHeaders(token) })
      if (res.ok) setDocuments(await res.json())
    } catch {
      // ignore
    }
  }

  const fetchTickets = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/tickets`, { headers: buildAuthHeaders(token) })
      if (res.ok) setTickets(await res.json())
    } catch {
      // ignore
    }
  }

  const fetchUsers = async () => {
    if (!token || user?.role !== 'admin') return
    try {
      const res = await fetch(`${API_BASE}/users`, { headers: buildAuthHeaders(token) })
      if (res.ok) setUsersList(await res.json())
    } catch {
      // ignore
    }
  }

  const fetchLogs = async () => {
    if (!token || user?.role !== 'admin') return
    try {
      const res = await fetch(`${API_BASE}/logs`, { headers: buildAuthHeaders(token) })
      if (res.ok) setLogs(await res.json())
    } catch {
      // ignore
    }
  }

  const fetchSuggestions = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/chat/suggestions?limit=4`, {
        headers: buildAuthHeaders(token),
      })
      if (res.ok) {
        setSuggestedPrompts(await res.json())
        return
      }
    } catch {
      // fallback below
    }
    const localPool: string[] = [
      ...documents.map((d) => `Jakie informacje zawiera dokument „${d.title}”?`),
      ...tickets.map((t) => `Czy w bazie wiedzy opisano temat zgłoszenia: „${t.title}”?`),
    ]
    setSuggestedPrompts([...localPool].sort(() => Math.random() - 0.5).slice(0, 4))
  }

  useEffect(() => {
    if (token && user) {
      void fetchDocuments()
      void fetchTickets()
      void fetchSuggestions()
      if (user.role === 'admin') {
        void fetchUsers()
        void fetchLogs()
      }
    }
  }, [token, user?.role])

  useEffect(() => {
    if (token && (documents.length > 0 || tickets.length > 0)) {
      void fetchSuggestions()
    }
  }, [documents.length, tickets.length])

  const handleSelectTab = (nextTab: Tab) => {
    setTab(nextTab)
    if (nextTab === 'chat') void fetchSuggestions()
    if (nextTab === 'documents') void fetchDocuments()
    if (nextTab === 'tickets') void fetchTickets()
    if (nextTab === 'users') void fetchUsers()
    if (nextTab === 'logs') void fetchLogs()
  }

  if (authChecking) {
    return (
      <div className="login-wrapper">
        <div>Ładowanie...</div>
      </div>
    )
  }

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
        }}
        onSelectTab={handleSelectTab}
        onLogout={logout}
      />

      <main className="main">
        <Topbar tab={tab} theme={theme} onToggleTheme={toggleTheme} />

        {tab === 'chat' && (
          <ChatSection
            token={token}
            user={user}
            sessionId={sessionId}
            messages={messages}
            setMessages={setMessages}
            suggestedPrompts={suggestedPrompts}
            onRefreshSuggestions={() => void fetchSuggestions()}
            onTicketCreated={async () => {
              await fetchTickets()
              setTab('tickets')
            }}
            onUnauthorized={logout}
          />
        )}

        {tab === 'documents' && (
          <DocumentsSection
            token={token}
            user={user}
            documents={documents}
            onRefresh={fetchDocuments}
          />
        )}

        {tab === 'tickets' && (
          <TicketsSection
            token={token}
            user={user}
            sessionId={sessionId}
            tickets={tickets}
            onRefresh={fetchTickets}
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

        {tab === 'logs' && user.role === 'admin' && (
          <LogsSection token={token} logs={logs} onRefresh={fetchLogs} />
        )}
      </main>
    </div>
  )
}
