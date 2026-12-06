import { FormEvent, useEffect, useState } from 'react'
import {
  Activity,
  Bot,
  Edit3,
  Eye,
  FilePlus,
  FileText,
  LifeBuoy,
  Lock,
  LogOut,
  MessageSquare,
  Moon,
  Plus,
  RefreshCw,
  ScrollText,
  Send,
  ShieldCheck,
  Sun,
  Trash2,
  Upload,
  User,
  UserPlus,
  Users,
  X,
} from 'lucide-react'

type Tab = 'chat' | 'documents' | 'tickets' | 'users' | 'logs'
type Theme = 'dark' | 'light'

interface UserInfo {
  id: string
  username: string
  email: string
  full_name: string
  role: 'employee' | 'admin'
  department: string
  created_at?: string
}

interface SourceChunk {
  chunk_id: string
  document_id: string
  document_title: string
  source_path: string
  author: string
  similarity: number
  content: string
}

interface SupportSuggestion {
  recommended_team: string
  reason: string
  can_create_ticket: boolean
}

interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: SourceChunk[]
  missing_knowledge?: boolean
  support_suggestion?: SupportSuggestion | null
  llm_mode?: string
  originalQuery?: string
}

interface DocumentInfo {
  id: string
  title: string
  filename: string
  author: string
  source_path: string
  content_type: string
  status: string
  chunk_count: number
  created_at: string
  updated_at: string
}

interface DocumentDetail extends DocumentInfo {
  raw_content: string
  chunks: { id: string; chunk_index: number; content: string }[]
}

interface TicketInfo {
  id: string
  session_id: string | null
  title: string
  description: string
  target_team: string
  priority: 'low' | 'medium' | 'high'
  status: 'open' | 'in_progress' | 'resolved'
  created_by: string
  created_at: string
}

interface QueryLogInfo {
  id: string
  session_id: string
  query: string
  matched_chunks: number
  top_similarity: number | null
  used_fallback: boolean
  latency_ms: number
  created_at: string
}

interface HealthResponse {
  status: string
  version: string
  backend: { status: string; detail?: string }
  database: { status: string; detail?: string }
  ollama: { status: string; detail?: string }
}

const API_BASE = '/api'

const QUICK_PROMPTS = [
  'Jak skonfigurować dostęp do wewnętrznego klastra Kubernetes?',
  'Jaka jest struktura organizacji i lista kontaktów do HR/IT?',
  'Jak przeprowadzić migrację mikrousługi?',
  'Jaka jest polityka zwrotów za prywatny odrzutowiec?',
]

const TEAMS = [
  'IT Helpdesk / SysAdmin',
  'Zespół DevOps / Platform',
  'Dział HR / People Ops',
  'Security / Bezpieczeństwo',
]

export default function App() {
  // --- Theme state (Monochrome Dark / Light toggle) ---
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = localStorage.getItem('op_theme')
    return saved === 'light' ? 'light' : 'dark'
  })

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('op_theme', theme)
  }, [theme])

  const toggleTheme = () => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))

  // --- Auth state ---
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('op_token'))
  const [user, setUser] = useState<UserInfo | null>(() => {
    const raw = localStorage.getItem('op_user')
    return raw ? (JSON.parse(raw) as UserInfo) : null
  })
  const [authChecking, setAuthChecking] = useState<boolean>(() => Boolean(localStorage.getItem('op_token')))
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [loginUser, setLoginUser] = useState('')
  const [loginPass, setLoginPass] = useState('')
  const [regUsername, setRegUsername] = useState('')
  const [regFullName, setRegFullName] = useState('')
  const [regEmail, setRegEmail] = useState('')
  const [regRole, setRegRole] = useState<'employee' | 'admin'>('employee')
  const [regDept, setRegDept] = useState('Engineering')
  const [regPass, setRegPass] = useState('')
  const [authError, setAuthError] = useState('')
  const [authBusy, setAuthBusy] = useState(false)

  // --- Navigation & Chat ---
  const [tab, setTab] = useState<Tab>('chat')
  const [sessionId] = useState(() => `sess-${Math.random().toString(36).slice(2, 10)}`)
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content:
        'Cześć! Jestem OfficePulse AI — lokalny asystent wiedzy firmy. Zadaj pytanie o procedury IT, onboarding, architekturę lub wybierz jeden z gotowych scenariuszy powyżej.',
    },
  ])
  const [query, setQuery] = useState('')
  const [sending, setSending] = useState(false)

  // --- Documents CRUD state ---
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [docSearch, setDocSearch] = useState('')
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadAuthor, setUploadAuthor] = useState('Administrator IT')
  const [uploading, setUploading] = useState(false)
  const [docNotice, setDocNotice] = useState('')
  const [viewingDoc, setViewingDoc] = useState<DocumentDetail | null>(null)
  const [docModalMode, setDocModalMode] = useState<'create' | 'edit' | null>(null)
  const [editingDocId, setEditingDocId] = useState<string | null>(null)
  const [docFormTitle, setDocFormTitle] = useState('')
  const [docFormAuthor, setDocFormAuthor] = useState('')
  const [docFormContent, setDocFormContent] = useState('')

  // --- Tickets CRUD state ---
  const [tickets, setTickets] = useState<TicketInfo[]>([])
  const [ticketFilter, setTicketFilter] = useState<string>('all')
  const [ticketModalMode, setTicketModalMode] = useState<'create' | 'edit' | null>(null)
  const [editingTicketId, setEditingTicketId] = useState<string | null>(null)
  const [ticketTitle, setTicketTitle] = useState('')
  const [ticketDesc, setTicketDesc] = useState('')
  const [ticketTeam, setTicketTeam] = useState(TEAMS[0])
  const [ticketPriority, setTicketPriority] = useState<'low' | 'medium' | 'high'>('medium')
  const [ticketStatus, setTicketStatus] = useState<'open' | 'in_progress' | 'resolved'>('open')

  // --- Users CRUD state (Admin) ---
  const [usersList, setUsersList] = useState<UserInfo[]>([])
  const [userModalMode, setUserModalMode] = useState<'create' | 'edit' | null>(null)
  const [editingUserId, setEditingUserId] = useState<string | null>(null)
  const [uUsername, setUUsername] = useState('')
  const [uFullName, setUFullName] = useState('')
  const [uEmail, setUEmail] = useState('')
  const [uDept, setUDept] = useState('Engineering')
  const [uRole, setURole] = useState<'employee' | 'admin'>('employee')
  const [uPassword, setUPassword] = useState('')
  const [userError, setUserError] = useState('')

  // --- Logs & Health ---
  const [logs, setLogs] = useState<QueryLogInfo[]>([])
  const [health, setHealth] = useState<HealthResponse | null>(null)

  const authHeaders = (extra: Record<string, string> = {}): Record<string, string> =>
    token ? { Authorization: `Bearer ${token}`, ...extra } : extra

  const logout = () => {
    localStorage.removeItem('op_token')
    localStorage.removeItem('op_user')
    setToken(null)
    setUser(null)
    setAuthChecking(false)
  }

  // Verify stored token against backend on startup
  useEffect(() => {
    if (!token) {
      setAuthChecking(false)
      return
    }
    let cancelled = false
    ;(async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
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

  const performLogin = async (username: string, password: string) => {
    setAuthBusy(true)
    setAuthError('')
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      })
      const data = await res.json()
      if (!res.ok) {
        setAuthError(data.detail || 'Nieprawidłowe dane logowania.')
        return
      }
      localStorage.setItem('op_token', data.access_token)
      localStorage.setItem('op_user', JSON.stringify(data.user))
      setToken(data.access_token)
      setUser(data.user)
      setTab('chat')
    } catch {
      setAuthError('Nie udało się połączyć z serwerem API.')
    } finally {
      setAuthBusy(false)
    }
  }

  const handleLoginSubmit = (e: FormEvent) => {
    e.preventDefault()
    void performLogin(loginUser, loginPass)
  }

  const handleRegisterSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setAuthBusy(true)
    setAuthError('')
    try {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: regUsername,
          full_name: regFullName,
          email: regEmail,
          role: regRole,
          department: regDept,
          password: regPass,
        }),
      })
      const data = await res.json()
      if (!res.ok) {
        setAuthError(data.detail || 'Nie udało się zarejestrować konta.')
        return
      }
      localStorage.setItem('op_token', data.access_token)
      localStorage.setItem('op_user', JSON.stringify(data.user))
      setToken(data.access_token)
      setUser(data.user)
      setTab('chat')
    } catch {
      setAuthError('Nie udało się połączyć z serwerem API.')
    } finally {
      setAuthBusy(false)
    }
  }

  const fetchHealth = async () => {
    try {
      const res = await fetch(`${API_BASE}/health`)
      if (res.ok) setHealth(await res.json())
    } catch {
      setHealth(null)
    }
  }

  const fetchDocuments = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/documents`, { headers: authHeaders() })
      if (res.ok) setDocuments(await res.json())
    } catch {
      // ignore
    }
  }

  const fetchTickets = async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_BASE}/tickets`, { headers: authHeaders() })
      if (res.ok) setTickets(await res.json())
    } catch {
      // ignore
    }
  }

  const fetchUsers = async () => {
    if (!token || user?.role !== 'admin') return
    try {
      const res = await fetch(`${API_BASE}/users`, { headers: authHeaders() })
      if (res.ok) setUsersList(await res.json())
    } catch {
      // ignore
    }
  }

  const fetchLogs = async () => {
    if (!token || user?.role !== 'admin') return
    try {
      const res = await fetch(`${API_BASE}/logs`, { headers: authHeaders() })
      if (res.ok) setLogs(await res.json())
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    void fetchHealth()
    if (token && user) {
      void fetchDocuments()
      void fetchTickets()
      if (user.role === 'admin') {
        void fetchUsers()
        void fetchLogs()
      }
    }
  }, [token, user?.role])

  // --- Chat ---
  const sendChat = async (textToSend: string) => {
    const trimmed = textToSend.trim()
    if (!trimmed || sending || !token) return

    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: 'user', content: trimmed }])
    setQuery('')
    setSending(true)

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ query: trimmed, session_id: sessionId }),
      })
      if (res.status === 401) {
        logout()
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
          llm_mode: data.llm_mode,
          originalQuery: trimmed,
        },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: 'Nie udało się połączyć z backendem OfficePulse AI. Sprawdź status kontenerów.',
        },
      ])
    } finally {
      setSending(false)
    }
  }

  // --- Documents CRUD handlers ---
  const handleUploadSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!uploadFile || uploading || !token) return
    setUploading(true)
    setDocNotice('')
    try {
      const form = new FormData()
      form.append('file', uploadFile)
      if (uploadTitle.trim()) form.append('title', uploadTitle.trim())
      form.append('author', uploadAuthor.trim() || user?.full_name || 'Administrator IT')
      const res = await fetch(`${API_BASE}/documents`, {
        method: 'POST',
        headers: authHeaders(),
        body: form,
      })
      const data = await res.json()
      if (!res.ok) {
        setDocNotice(data.detail || 'Błąd podczas indeksowania dokumentu.')
      } else {
        setDocNotice(data.message)
        setUploadFile(null)
        setUploadTitle('')
        await fetchDocuments()
        await fetchHealth()
      }
    } catch {
      setDocNotice('Błąd połączenia z API podczas przesyłania pliku.')
    } finally {
      setUploading(false)
    }
  }

  const openViewDoc = async (docId: string) => {
    const res = await fetch(`${API_BASE}/documents/${docId}`, { headers: authHeaders() })
    if (res.ok) setViewingDoc(await res.json())
  }

  const openCreateDocModal = () => {
    setDocModalMode('create')
    setEditingDocId(null)
    setDocFormTitle('')
    setDocFormAuthor(user?.full_name || 'Administrator IT')
    setDocFormContent('')
  }

  const openEditDocModal = async (docId: string) => {
    const res = await fetch(`${API_BASE}/documents/${docId}`, { headers: authHeaders() })
    if (!res.ok) return
    const detail: DocumentDetail = await res.json()
    setDocModalMode('edit')
    setEditingDocId(detail.id)
    setDocFormTitle(detail.title)
    setDocFormAuthor(detail.author)
    setDocFormContent(detail.raw_content)
  }

  const handleSaveDocModal = async (e: FormEvent) => {
    e.preventDefault()
    if (!token) return
    if (docModalMode === 'create') {
      const res = await fetch(`${API_BASE}/documents/text`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          title: docFormTitle,
          author: docFormAuthor,
          content: docFormContent,
        }),
      })
      const data = await res.json()
      if (res.ok) {
        setDocNotice(data.message)
        setDocModalMode(null)
        await fetchDocuments()
        await fetchHealth()
      } else {
        setDocNotice(data.detail || 'Błąd zapisu dokumentu.')
      }
    } else if (docModalMode === 'edit' && editingDocId) {
      const res = await fetch(`${API_BASE}/documents/${editingDocId}`, {
        method: 'PUT',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          title: docFormTitle,
          author: docFormAuthor,
          content: docFormContent,
        }),
      })
      const data = await res.json()
      if (res.ok) {
        setDocNotice(`Zaktualizowano i ponownie zindeksowano dokument '${data.title}'.`)
        setDocModalMode(null)
        await fetchDocuments()
      } else {
        setDocNotice(data.detail || 'Błąd aktualizacji dokumentu.')
      }
    }
  }

  const handleDeleteDoc = async (doc: DocumentInfo) => {
    if (!window.confirm(`Czy na pewno usunąć dokument "${doc.title}" wraz z jego wektorami?`)) return
    const res = await fetch(`${API_BASE}/documents/${doc.id}`, {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (res.ok) {
      setDocNotice(`Usunięto dokument '${doc.title}'.`)
      await fetchDocuments()
      await fetchHealth()
    }
  }

  // --- Tickets CRUD handlers ---
  const handleCreateTicketFromChat = async (msg: ChatMessage) => {
    if (!msg.support_suggestion || !token) return
    const res = await fetch(`${API_BASE}/tickets`, {
      method: 'POST',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({
        session_id: sessionId,
        title: `Brak w bazie wiedzy: ${(msg.originalQuery || 'Zapytanie pracownika').slice(0, 80)}`,
        description: msg.originalQuery || msg.content,
        target_team: msg.support_suggestion.recommended_team,
        priority: 'medium',
      }),
    })
    if (res.ok) {
      await fetchTickets()
      setTab('tickets')
    }
  }

  const openCreateTicketModal = () => {
    setTicketModalMode('create')
    setEditingTicketId(null)
    setTicketTitle('')
    setTicketDesc('')
    setTicketTeam(TEAMS[0])
    setTicketPriority('medium')
    setTicketStatus('open')
  }

  const openEditTicketModal = (t: TicketInfo) => {
    setTicketModalMode('edit')
    setEditingTicketId(t.id)
    setTicketTitle(t.title)
    setTicketDesc(t.description)
    setTicketTeam(t.target_team)
    setTicketPriority(t.priority)
    setTicketStatus(t.status)
  }

  const handleSaveTicketModal = async (e: FormEvent) => {
    e.preventDefault()
    if (!token) return
    if (ticketModalMode === 'create') {
      const res = await fetch(`${API_BASE}/tickets`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          session_id: sessionId,
          title: ticketTitle,
          description: ticketDesc,
          target_team: ticketTeam,
          priority: ticketPriority,
        }),
      })
      if (res.ok) {
        setTicketModalMode(null)
        await fetchTickets()
      }
    } else if (ticketModalMode === 'edit' && editingTicketId) {
      const body: Record<string, string> = {
        title: ticketTitle,
        description: ticketDesc,
        target_team: ticketTeam,
        priority: ticketPriority,
      }
      if (user?.role === 'admin') body.status = ticketStatus
      const res = await fetch(`${API_BASE}/tickets/${editingTicketId}`, {
        method: 'PUT',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(body),
      })
      if (res.ok) {
        setTicketModalMode(null)
        await fetchTickets()
      }
    }
  }

  const handleQuickTicketStatus = async (ticketId: string, status: string) => {
    if (!token || user?.role !== 'admin') return
    const res = await fetch(`${API_BASE}/tickets/${ticketId}`, {
      method: 'PATCH',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ status }),
    })
    if (res.ok) await fetchTickets()
  }

  const handleDeleteTicket = async (t: TicketInfo) => {
    if (!window.confirm(`Usunąć zgłoszenie "${t.title}"?`)) return
    const res = await fetch(`${API_BASE}/tickets/${t.id}`, {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (res.ok) await fetchTickets()
  }

  // --- Users CRUD handlers (Admin) ---
  const openCreateUserModal = () => {
    setUserModalMode('create')
    setEditingUserId(null)
    setUUsername('')
    setUFullName('')
    setUEmail('')
    setUDept('Engineering')
    setURole('employee')
    setUPassword('')
    setUserError('')
  }

  const openEditUserModal = (u: UserInfo) => {
    setUserModalMode('edit')
    setEditingUserId(u.id)
    setUUsername(u.username)
    setUFullName(u.full_name)
    setUEmail(u.email || '')
    setUDept(u.department)
    setURole(u.role)
    setUPassword('')
    setUserError('')
  }

  const handleSaveUserModal = async (e: FormEvent) => {
    e.preventDefault()
    setUserError('')
    if (userModalMode === 'create') {
      const res = await fetch(`${API_BASE}/users`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          username: uUsername,
          full_name: uFullName,
          email: uEmail,
          department: uDept,
          role: uRole,
          password: uPassword,
        }),
      })
      const data = await res.json()
      if (!res.ok) {
        setUserError(data.detail || 'Błąd tworzenia użytkownika.')
        return
      }
      setUserModalMode(null)
      await fetchUsers()
    } else if (userModalMode === 'edit' && editingUserId) {
      const payload: Record<string, string> = {
        full_name: uFullName,
        email: uEmail,
        department: uDept,
        role: uRole,
      }
      if (uPassword.trim()) payload.password = uPassword.trim()
      const res = await fetch(`${API_BASE}/users/${editingUserId}`, {
        method: 'PUT',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(payload),
      })
      const data = await res.json()
      if (!res.ok) {
        setUserError(data.detail || 'Błąd edycji użytkownika.')
        return
      }
      setUserModalMode(null)
      await fetchUsers()
    }
  }

  const handleDeleteUser = async (u: UserInfo) => {
    if (!window.confirm(`Usunąć konto użytkownika "${u.username}"?`)) return
    const res = await fetch(`${API_BASE}/users/${u.id}`, {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (res.ok) await fetchUsers()
  }

  // --- Logs CRUD handlers ---
  const handleDeleteLog = async (logId: string) => {
    const res = await fetch(`${API_BASE}/logs/${logId}`, {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (res.ok) await fetchLogs()
  }

  const handleClearLogs = async () => {
    if (!window.confirm('Wyczyścić wszystkie logi audytowe zapytań?')) return
    const res = await fetch(`${API_BASE}/logs`, {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (res.ok) await fetchLogs()
  }

  // --- Auth Gate Render ---
  if (authChecking) {
    return (
      <div className="login-wrapper">
        <div style={{ color: 'var(--muted)' }}>Weryfikacja sesji użytkownika...</div>
      </div>
    )
  }

  if (!token || !user) {
    return (
      <div className="login-wrapper">
        <div className="login-card">
          <div className="brand-row">
            <div className="brand">
              <div className="brand-icon">OP</div>
              <div>
                <h1>OfficePulse AI</h1>
                <p>System uwierzytelniania i ról (RBAC)</p>
              </div>
            </div>
            <button
              type="button"
              className="theme-toggle"
              onClick={toggleTheme}
              title="Przełącz tryb ciemny / jasny"
            >
              {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
              {theme === 'dark' ? 'Jasny' : 'Ciemny'}
            </button>
          </div>

          <div className="auth-tabs">
            <button
              type="button"
              className={`auth-tab ${authMode === 'login' ? 'active' : ''}`}
              onClick={() => {
                setAuthMode('login')
                setAuthError('')
              }}
            >
              Logowanie
            </button>
            <button
              type="button"
              className={`auth-tab ${authMode === 'register' ? 'active' : ''}`}
              onClick={() => {
                setAuthMode('register')
                setAuthError('')
              }}
            >
              Rejestracja konta
            </button>
          </div>

          {authMode === 'login' ? (
            <form onSubmit={handleLoginSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div>
                <label className="field-label">Login użytkownika</label>
                <input
                  className="input"
                  placeholder="np. pracownik lub admin"
                  value={loginUser}
                  onChange={(e) => setLoginUser(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="field-label">Hasło</label>
                <input
                  className="input"
                  type="password"
                  placeholder="••••••••"
                  value={loginPass}
                  onChange={(e) => setLoginPass(e.target.value)}
                  required
                />
              </div>
              {authError && <div className="error-msg">{authError}</div>}
              <button className="btn" type="submit" disabled={authBusy} style={{ justifyContent: 'center' }}>
                <Lock size={16} /> {authBusy ? 'Logowanie...' : 'Zaloguj się'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegisterSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div>
                <label className="field-label">Login (min. 3 znaki)</label>
                <input
                  className="input"
                  placeholder="np. jkowalski"
                  value={regUsername}
                  onChange={(e) => setRegUsername(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="field-label">Imię i nazwisko</label>
                <input
                  className="input"
                  placeholder="np. Jan Kowalski"
                  value={regFullName}
                  onChange={(e) => setRegFullName(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="field-label">Adres e-mail</label>
                <input
                  className="input"
                  type="email"
                  placeholder="jan.kowalski@officepulse.local"
                  value={regEmail}
                  onChange={(e) => setRegEmail(e.target.value)}
                />
              </div>
              <div>
                <label className="field-label">Grupa użytkowników (rola i uprawnienia)</label>
                <select
                  className="select"
                  value={regRole}
                  onChange={(e) => setRegRole(e.target.value as 'employee' | 'admin')}
                >
                  <option value="employee">Pracownik / Inżynier (End User)</option>
                  <option value="admin">Administrator IT / HR (Content Manager)</option>
                </select>
              </div>
              <div>
                <label className="field-label">Dział</label>
                <select className="select" value={regDept} onChange={(e) => setRegDept(e.target.value)}>
                  <option value="Engineering">Engineering</option>
                  <option value="IT / DevOps">IT / DevOps</option>
                  <option value="HR / People Ops">HR / People Ops</option>
                  <option value="QA / Testing">QA / Testing</option>
                  <option value="Product / Design">Product / Design</option>
                </select>
              </div>
              <div>
                <label className="field-label">Hasło (min. 4 znaki)</label>
                <input
                  className="input"
                  type="password"
                  placeholder="••••••••"
                  value={regPass}
                  onChange={(e) => setRegPass(e.target.value)}
                  required
                />
              </div>
              {authError && <div className="error-msg">{authError}</div>}
              <button className="btn" type="submit" disabled={authBusy} style={{ justifyContent: 'center' }}>
                <UserPlus size={16} /> {authBusy ? 'Tworzenie konta...' : 'Zarejestruj i zaloguj'}
              </button>
            </form>
          )}

          <div style={{ borderTop: '1px solid var(--border)', paddingTop: 12 }}>
            <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginBottom: 8 }}>
              Konta demonstracyjne (kliknij, aby zalogować):
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <button
                className="btn secondary"
                type="button"
                onClick={() => void performLogin('pracownik', 'demo123')}
                style={{ justifyContent: 'space-between' }}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <User size={15} /> Pracownik / Inżynier
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>pracownik / demo123</span>
              </button>
              <button
                className="btn secondary"
                type="button"
                onClick={() => void performLogin('admin', 'admin123')}
                style={{ justifyContent: 'space-between' }}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <ShieldCheck size={15} /> Administrator IT (Content Manager)
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>admin / admin123</span>
              </button>
              <button
                className="btn secondary"
                type="button"
                onClick={() => void performLogin('hr', 'hr123')}
                style={{ justifyContent: 'space-between' }}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <ShieldCheck size={15} /> HR Manager (Content Manager)
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>hr / hr123</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    )
  }

  const filteredDocs = documents.filter(
    (d) =>
      d.title.toLowerCase().includes(docSearch.toLowerCase()) ||
      d.filename.toLowerCase().includes(docSearch.toLowerCase()) ||
      d.author.toLowerCase().includes(docSearch.toLowerCase()),
  )

  const filteredTickets =
    ticketFilter === 'all' ? tickets : tickets.filter((t) => t.status === ticketFilter)

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand-row">
          <div className="brand">
            <div className="brand-icon">OP</div>
            <div>
              <h1>OfficePulse AI</h1>
              <p>Lokalny asystent RAG • MVP</p>
            </div>
          </div>
        </div>

        <div className="user-box">
          <div style={{ fontWeight: 600 }}>{user.full_name}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
            @{user.username} • {user.department}
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 2 }}>
            <span className="role-pill">
              {user.role === 'admin' ? 'Administrator IT/HR' : 'Pracownik / Inżynier'}
            </span>
            <button
              onClick={logout}
              title="Wyloguj"
              style={{
                background: 'none',
                border: 'none',
                color: 'var(--muted)',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: 4,
                fontSize: '0.75rem',
              }}
            >
              <LogOut size={13} /> Wyloguj
            </button>
          </div>
        </div>

        <nav className="nav">
          <button className={`nav-btn ${tab === 'chat' ? 'active' : ''}`} onClick={() => setTab('chat')}>
            <MessageSquare size={18} /> Czat z asystentem
          </button>
          <button
            className={`nav-btn ${tab === 'documents' ? 'active' : ''}`}
            onClick={() => {
              setTab('documents')
              void fetchDocuments()
            }}
          >
            <FileText size={18} /> Baza wiedzy ({documents.length})
          </button>
          <button
            className={`nav-btn ${tab === 'tickets' ? 'active' : ''}`}
            onClick={() => {
              setTab('tickets')
              void fetchTickets()
            }}
          >
            <LifeBuoy size={18} /> Zgłoszenia CRUD ({tickets.length})
          </button>
          {user.role === 'admin' && (
            <>
              <button
                className={`nav-btn ${tab === 'users' ? 'active' : ''}`}
                onClick={() => {
                  setTab('users')
                  void fetchUsers()
                }}
              >
                <Users size={18} /> Użytkownicy CRUD ({usersList.length})
              </button>
              <button
                className={`nav-btn ${tab === 'logs' ? 'active' : ''}`}
                onClick={() => {
                  setTab('logs')
                  void fetchLogs()
                }}
              >
                <ScrollText size={18} /> Audyt zapytań ({logs.length})
              </button>
            </>
          )}
        </nav>

        <div className="health-box">
          <div className="health-header">
            <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <Activity size={14} /> Status modułów
            </span>
            <button
              onClick={() => void fetchHealth()}
              style={{ background: 'none', border: 'none', color: 'var(--muted)', cursor: 'pointer' }}
              title="Odśwież status"
            >
              <RefreshCw size={13} />
            </button>
          </div>
          <div className="health-row">
            <span>
              <span className={`dot ${health?.backend.status || 'error'}`} />
              FastAPI
            </span>
            <span>{health?.backend.status || 'offline'}</span>
          </div>
          <div className="health-row">
            <span>
              <span className={`dot ${health?.database.status || 'error'}`} />
              pgvector
            </span>
            <span>{health?.database.status || 'offline'}</span>
          </div>
          <div className="health-row">
            <span>
              <span className={`dot ${health?.ollama.status || 'offline'}`} />
              Ollama LLM
            </span>
            <span>{health?.ollama.status || 'offline'}</span>
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <h2>
            {tab === 'chat' && 'Asystent wiedzy i onboarding'}
            {tab === 'documents' && 'Baza wiedzy — Zarządzanie dokumentami (CRUD)'}
            {tab === 'tickets' && 'System zgłoszeń wsparcia (CRUD)'}
            {tab === 'users' && 'Zarządzanie użytkownikami i rolami (CRUD)'}
            {tab === 'logs' && 'Audyt logów zapytań i jakości odpowiedzi RAG'}
          </h2>
          <div className="actions-row">
            <button
              type="button"
              className="theme-toggle"
              onClick={toggleTheme}
              title="Przełącz tryb ciemny / jasny"
            >
              {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
              {theme === 'dark' ? 'Tryb jasny' : 'Tryb ciemny'}
            </button>
            <span className="pill">Sesja: {sessionId}</span>
          </div>
        </header>

        {/* ==================== CHAT TAB ==================== */}
        {tab === 'chat' && (
          <>
            <div className="content">
              <div className="chips">
                {QUICK_PROMPTS.map((p) => (
                  <button key={p} className="chip" onClick={() => void sendChat(p)}>
                    {p}
                  </button>
                ))}
              </div>

              <div className="messages">
                {messages.map((m) => (
                  <div key={m.id} className={`msg ${m.role}`}>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 6,
                        marginBottom: 4,
                        fontSize: '0.78rem',
                        opacity: 0.8,
                      }}
                    >
                      {m.role === 'assistant' ? <Bot size={14} /> : null}
                      <span>
                        {m.role === 'assistant'
                          ? `OfficePulse AI${m.llm_mode ? ` (${m.llm_mode})` : ''}`
                          : user.full_name}
                      </span>
                    </div>
                    <div>{m.content}</div>

                    {m.sources && m.sources.length > 0 && (
                      <div className="sources">
                        <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Wykorzystane źródła (RAG):</div>
                        {m.sources.map((s) => (
                          <div key={s.chunk_id} className="source-item">
                            <strong>{s.document_title}</strong> • {s.source_path} • dopasowanie{' '}
                            {(s.similarity * 100).toFixed(0)}%
                          </div>
                        ))}
                      </div>
                    )}

                    {m.missing_knowledge && m.support_suggestion && (
                      <div className="ticket-banner">
                        <span>
                          Brak danych w bazie. Sugerowany zespół:{' '}
                          <strong>{m.support_suggestion.recommended_team}</strong>
                        </span>
                        <button className="btn sm" onClick={() => void handleCreateTicketFromChat(m)}>
                          <LifeBuoy size={14} /> Wygeneruj ticket
                        </button>
                      </div>
                    )}
                  </div>
                ))}
                {sending && <div className="msg assistant">Przeszukuję bazę wektorową i generuję odpowiedź...</div>}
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
                placeholder="Zadaj pytanie (np. Jak skonfigurować dostęp do klastra Kubernetes?)..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button className="btn" type="submit" disabled={sending || !query.trim()}>
                <Send size={16} /> Wyślij
              </button>
            </form>
          </>
        )}

        {/* ==================== DOCUMENTS CRUD TAB ==================== */}
        {tab === 'documents' && (
          <div className="content">
            {user.role === 'admin' ? (
              <div className="card">
                <div className="card-header">
                  <h3>Dodaj dokument z pliku (.md / .pdf / .txt) lub utwórz w edytorze</h3>
                  <button className="btn secondary" type="button" onClick={openCreateDocModal}>
                    <FilePlus size={16} /> + Utwórz dokument w edytorze
                  </button>
                </div>
                <form onSubmit={handleUploadSubmit}>
                  <div className="form-grid">
                    <input
                      className="input"
                      type="file"
                      accept=".md,.txt,.pdf"
                      onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    />
                    <input
                      className="input"
                      placeholder="Tytuł dokumentu (opcjonalnie)"
                      value={uploadTitle}
                      onChange={(e) => setUploadTitle(e.target.value)}
                    />
                    <input
                      className="input"
                      placeholder="Autor"
                      value={uploadAuthor}
                      onChange={(e) => setUploadAuthor(e.target.value)}
                    />
                  </div>
                  <button className="btn" type="submit" disabled={!uploadFile || uploading}>
                    <Upload size={16} /> {uploading ? 'Indeksowanie...' : 'Wgraj i indeksuj plik'}
                  </button>
                  {docNotice && <div className="notice-msg">{docNotice}</div>}
                </form>
              </div>
            ) : (
              <div className="card" style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>
                Zalogowano jako <strong>Pracownik / Inżynier</strong> — możesz przeglądać i czytać pełną treść dokumentów. Dodawanie, edycja i usuwanie dokumentów wymaga roli <strong>Administratora IT / HR</strong>.
              </div>
            )}

            <div className="card">
              <div className="card-header">
                <h3>Zindeksowane dokumenty ({filteredDocs.length})</h3>
                <input
                  className="input"
                  style={{ maxWidth: 260 }}
                  placeholder="Szukaj po tytule lub autorze..."
                  value={docSearch}
                  onChange={(e) => setDocSearch(e.target.value)}
                />
              </div>
              <table className="table">
                <thead>
                  <tr>
                    <th>Tytuł</th>
                    <th>Plik</th>
                    <th>Autor</th>
                    <th>Fragmenty</th>
                    <th>Aktualizacja</th>
                    <th>Akcje CRUD</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredDocs.map((d) => (
                    <tr key={d.id}>
                      <td>
                        <strong>{d.title}</strong>
                      </td>
                      <td>{d.filename}</td>
                      <td>{d.author}</td>
                      <td>
                        <span className="badge">{d.chunk_count} chunków</span>
                      </td>
                      <td>{new Date(d.updated_at).toLocaleString('pl-PL')}</td>
                      <td>
                        <div className="actions-row">
                          <button className="btn secondary sm" onClick={() => void openViewDoc(d.id)}>
                            <Eye size={13} /> Podgląd
                          </button>
                          {user.role === 'admin' && (
                            <>
                              <button className="btn secondary sm" onClick={() => void openEditDocModal(d.id)}>
                                <Edit3 size={13} /> Edytuj
                              </button>
                              <button className="btn danger sm" onClick={() => void handleDeleteDoc(d)}>
                                <Trash2 size={13} /> Usuń
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* ==================== TICKETS CRUD TAB ==================== */}
        {tab === 'tickets' && (
          <div className="content">
            <div className="card">
              <div className="card-header">
                <h3>Zgłoszenia wsparcia ({filteredTickets.length})</h3>
                <div className="actions-row">
                  <select
                    className="select"
                    style={{ width: 170 }}
                    value={ticketFilter}
                    onChange={(e) => setTicketFilter(e.target.value)}
                  >
                    <option value="all">Wszystkie statusy</option>
                    <option value="open">Otwarte (open)</option>
                    <option value="in_progress">W trakcie (in_progress)</option>
                    <option value="resolved">Rozwiązane (resolved)</option>
                  </select>
                  <button className="btn" onClick={openCreateTicketModal}>
                    <Plus size={16} /> Nowe zgłoszenie
                  </button>
                </div>
              </div>

              {filteredTickets.length === 0 ? (
                <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>Brak zgłoszeń dla wybranego filtra.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Tytuł i opis</th>
                      <th>Zespół docelowy</th>
                      <th>Priorytet</th>
                      <th>Zgłaszający</th>
                      <th>Status</th>
                      <th>Akcje CRUD</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredTickets.map((t) => {
                      const canModify =
                        user.role === 'admin' || t.created_by.toLowerCase() === user.username.toLowerCase()
                      return (
                        <tr key={t.id}>
                          <td>
                            <div style={{ fontWeight: 600 }}>{t.title}</div>
                            <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 3 }}>
                              {t.description}
                            </div>
                          </td>
                          <td>{t.target_team}</td>
                          <td>
                            <span className={`badge ${t.priority}`}>{t.priority}</span>
                          </td>
                          <td>@{t.created_by}</td>
                          <td>
                            {user.role === 'admin' ? (
                              <select
                                className="select"
                                value={t.status}
                                onChange={(e) => void handleQuickTicketStatus(t.id, e.target.value)}
                                style={{ padding: '4px 8px', fontSize: '0.78rem', width: 130 }}
                              >
                                <option value="open">open</option>
                                <option value="in_progress">in_progress</option>
                                <option value="resolved">resolved</option>
                              </select>
                            ) : (
                              <span className={`badge ${t.status}`}>{t.status}</span>
                            )}
                          </td>
                          <td>
                            <div className="actions-row">
                              {canModify && (
                                <>
                                  <button className="btn secondary sm" onClick={() => openEditTicketModal(t)}>
                                    <Edit3 size={13} /> Edytuj
                                  </button>
                                  <button className="btn danger sm" onClick={() => void handleDeleteTicket(t)}>
                                    <Trash2 size={13} /> Usuń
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
          </div>
        )}

        {/* ==================== USERS CRUD TAB (Admin) ==================== */}
        {tab === 'users' && user.role === 'admin' && (
          <div className="content">
            <div className="card">
              <div className="card-header">
                <h3>Konta użytkowników w systemie ({usersList.length})</h3>
                <button className="btn" onClick={openCreateUserModal}>
                  <UserPlus size={16} /> Dodaj użytkownika
                </button>
              </div>

              <table className="table">
                <thead>
                  <tr>
                    <th>Login</th>
                    <th>Imię i nazwisko</th>
                    <th>E-mail</th>
                    <th>Dział</th>
                    <th>Rola</th>
                    <th>Akcje CRUD</th>
                  </tr>
                </thead>
                <tbody>
                  {usersList.map((u) => (
                    <tr key={u.id}>
                      <td>
                        <strong>@{u.username}</strong>
                      </td>
                      <td>{u.full_name}</td>
                      <td>{u.email || '—'}</td>
                      <td>{u.department}</td>
                      <td>
                        <span className={`badge ${u.role === 'admin' ? 'open' : 'resolved'}`}>
                          {u.role === 'admin' ? 'admin (IT/HR)' : 'employee'}
                        </span>
                      </td>
                      <td>
                        <div className="actions-row">
                          <button className="btn secondary sm" onClick={() => openEditUserModal(u)}>
                            <Edit3 size={13} /> Edytuj
                          </button>
                          {u.username.toLowerCase() !== user.username.toLowerCase() && (
                            <button className="btn danger sm" onClick={() => void handleDeleteUser(u)}>
                              <Trash2 size={13} /> Usuń
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* ==================== AUDIT LOGS CRUD TAB (Admin) ==================== */}
        {tab === 'logs' && user.role === 'admin' && (
          <div className="content">
            <div className="card">
              <div className="card-header">
                <h3>Audyt zapytań i jakości odpowiedzi RAG ({logs.length})</h3>
                {logs.length > 0 && (
                  <button className="btn danger sm" onClick={() => void handleClearLogs()}>
                    <Trash2 size={13} /> Wyczyść logi
                  </button>
                )}
              </div>
              <table className="table">
                <thead>
                  <tr>
                    <th>Zapytanie</th>
                    <th>Dopasowane chunki</th>
                    <th>Top similarity</th>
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
                      <td>{l.top_similarity !== null ? `${(l.top_similarity * 100).toFixed(0)}%` : '—'}</td>
                      <td>{l.used_fallback ? 'Tak' : 'Nie'}</td>
                      <td>{l.latency_ms} ms</td>
                      <td>
                        <button className="btn danger sm" onClick={() => void handleDeleteLog(l.id)}>
                          <Trash2 size={13} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>

      {/* ==================== MODAL: VIEW DOCUMENT ==================== */}
      {viewingDoc && (
        <div className="modal-backdrop" onClick={() => setViewingDoc(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{viewingDoc.title}</h3>
              <button className="btn secondary sm" onClick={() => setViewingDoc(null)}>
                <X size={15} /> Zamknij
              </button>
            </div>
            <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
              Plik: <strong>{viewingDoc.filename}</strong> • Autor: <strong>{viewingDoc.author}</strong> • Liczba
              wektorów: <strong>{viewingDoc.chunk_count}</strong>
            </div>
            <div>
              <div className="field-label">Pełna treść dokumentu:</div>
              <div className="pre-box">{viewingDoc.raw_content}</div>
            </div>
            <div>
              <div className="field-label">Zindeksowane fragmenty w pgvector ({viewingDoc.chunks.length}):</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 200, overflowY: 'auto' }}>
                {viewingDoc.chunks.map((c) => (
                  <div key={c.id} className="source-item">
                    <strong>Chunk #{c.chunk_index + 1}:</strong> {c.content}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ==================== MODAL: CREATE / EDIT DOCUMENT ==================== */}
      {docModalMode && (
        <div className="modal-backdrop" onClick={() => setDocModalMode(null)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={handleSaveDocModal}>
            <div className="modal-header">
              <h3>{docModalMode === 'create' ? 'Nowy dokument w bazie wiedzy' : 'Edycja dokumentu (re-indeksacja RAG)'}</h3>
              <button className="btn secondary sm" type="button" onClick={() => setDocModalMode(null)}>
                <X size={15} />
              </button>
            </div>
            <div className="form-grid">
              <div>
                <label className="field-label">Tytuł dokumentu</label>
                <input
                  className="input"
                  value={docFormTitle}
                  onChange={(e) => setDocFormTitle(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="field-label">Autor</label>
                <input
                  className="input"
                  value={docFormAuthor}
                  onChange={(e) => setDocFormAuthor(e.target.value)}
                  required
                />
              </div>
            </div>
            <div>
              <label className="field-label">Treść dokumentu (Markdown)</label>
              <textarea
                className="textarea"
                style={{ minHeight: 220 }}
                value={docFormContent}
                onChange={(e) => setDocFormContent(e.target.value)}
                required
              />
            </div>
            <div className="actions-row" style={{ justifyContent: 'flex-end' }}>
              <button className="btn secondary" type="button" onClick={() => setDocModalMode(null)}>
                Anuluj
              </button>
              <button className="btn" type="submit">
                Zapisz i przelicz wektory
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ==================== MODAL: CREATE / EDIT TICKET ==================== */}
      {ticketModalMode && (
        <div className="modal-backdrop" onClick={() => setTicketModalMode(null)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={handleSaveTicketModal}>
            <div className="modal-header">
              <h3>{ticketModalMode === 'create' ? 'Nowe zgłoszenie wsparcia' : 'Edycja zgłoszenia'}</h3>
              <button className="btn secondary sm" type="button" onClick={() => setTicketModalMode(null)}>
                <X size={15} />
              </button>
            </div>
            <div>
              <label className="field-label">Tytuł zgłoszenia</label>
              <input
                className="input"
                value={ticketTitle}
                onChange={(e) => setTicketTitle(e.target.value)}
                placeholder="Krótki opis problemu lub brakującej procedury..."
                required
              />
            </div>
            <div className="form-grid">
              <div>
                <label className="field-label">Zespół docelowy</label>
                <select className="select" value={ticketTeam} onChange={(e) => setTicketTeam(e.target.value)}>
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
                  value={ticketPriority}
                  onChange={(e) => setTicketPriority(e.target.value as 'low' | 'medium' | 'high')}
                >
                  <option value="low">Niski (low)</option>
                  <option value="medium">Średni (medium)</option>
                  <option value="high">Wysoki (high)</option>
                </select>
              </div>
              {ticketModalMode === 'edit' && user.role === 'admin' && (
                <div>
                  <label className="field-label">Status zgłoszenia</label>
                  <select
                    className="select"
                    value={ticketStatus}
                    onChange={(e) => setTicketStatus(e.target.value as 'open' | 'in_progress' | 'resolved')}
                  >
                    <option value="open">open</option>
                    <option value="in_progress">in_progress</option>
                    <option value="resolved">resolved</option>
                  </select>
                </div>
              )}
            </div>
            <div>
              <label className="field-label">Szczegółowy opis</label>
              <textarea
                className="textarea"
                value={ticketDesc}
                onChange={(e) => setTicketDesc(e.target.value)}
                required
              />
            </div>
            <div className="actions-row" style={{ justifyContent: 'flex-end' }}>
              <button className="btn secondary" type="button" onClick={() => setTicketModalMode(null)}>
                Anuluj
              </button>
              <button className="btn" type="submit">
                {ticketModalMode === 'create' ? 'Utwórz zgłoszenie' : 'Zapisz zmiany'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ==================== MODAL: CREATE / EDIT USER (Admin) ==================== */}
      {userModalMode && (
        <div className="modal-backdrop" onClick={() => setUserModalMode(null)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={handleSaveUserModal}>
            <div className="modal-header">
              <h3>{userModalMode === 'create' ? 'Dodaj nowego użytkownika' : `Edycja konta @${uUsername}`}</h3>
              <button className="btn secondary sm" type="button" onClick={() => setUserModalMode(null)}>
                <X size={15} />
              </button>
            </div>
            <div className="form-grid">
              <div>
                <label className="field-label">Login</label>
                <input
                  className="input"
                  value={uUsername}
                  onChange={(e) => setUUsername(e.target.value)}
                  disabled={userModalMode === 'edit'}
                  required
                />
              </div>
              <div>
                <label className="field-label">Imię i nazwisko</label>
                <input className="input" value={uFullName} onChange={(e) => setUFullName(e.target.value)} required />
              </div>
            </div>
            <div className="form-grid">
              <div>
                <label className="field-label">Adres e-mail</label>
                <input className="input" type="email" value={uEmail} onChange={(e) => setUEmail(e.target.value)} />
              </div>
              <div>
                <label className="field-label">Dział</label>
                <input className="input" value={uDept} onChange={(e) => setUDept(e.target.value)} required />
              </div>
            </div>
            <div className="form-grid">
              <div>
                <label className="field-label">Rola w systemie (RBAC)</label>
                <select
                  className="select"
                  value={uRole}
                  onChange={(e) => setURole(e.target.value as 'employee' | 'admin')}
                >
                  <option value="employee">Pracownik / Inżynier (employee)</option>
                  <option value="admin">Administrator IT / HR (admin)</option>
                </select>
              </div>
              <div>
                <label className="field-label">
                  {userModalMode === 'create' ? 'Hasło startowe' : 'Nowe hasło (zostaw puste bez zmian)'}
                </label>
                <input
                  className="input"
                  type="password"
                  value={uPassword}
                  onChange={(e) => setUPassword(e.target.value)}
                  required={userModalMode === 'create'}
                />
              </div>
            </div>
            {userError && <div className="error-msg">{userError}</div>}
            <div className="actions-row" style={{ justifyContent: 'flex-end' }}>
              <button className="btn secondary" type="button" onClick={() => setUserModalMode(null)}>
                Anuluj
              </button>
              <button className="btn" type="submit">
                Zapisz użytkownika
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
