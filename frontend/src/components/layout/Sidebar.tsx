import { Tab, UserInfo } from '../../types'

interface SidebarProps {
  user: UserInfo
  tab: Tab
  counts: {
    documents: number
    tickets: number
    users: number
    logs: number
  }
  onSelectTab: (tab: Tab) => void
  onLogout: () => void
}

export function Sidebar({ user, tab, counts, onSelectTab, onLogout }: SidebarProps) {
  return (
    <aside className="sidebar">
      <h1 className="app-title">OfficePulse AI</h1>

      <div className="user-row">
        <span>{user.username}</span>
        <button className="btn secondary sm" onClick={onLogout}>
          Wyloguj
        </button>
      </div>

      <nav className="nav">
        <button className={`nav-btn ${tab === 'chat' ? 'active' : ''}`} onClick={() => onSelectTab('chat')}>
          Czat
        </button>
        <button
          className={`nav-btn ${tab === 'documents' ? 'active' : ''}`}
          onClick={() => onSelectTab('documents')}
        >
          Baza wiedzy ({counts.documents})
        </button>
        <button
          className={`nav-btn ${tab === 'tickets' ? 'active' : ''}`}
          onClick={() => onSelectTab('tickets')}
        >
          Zgłoszenia ({counts.tickets})
        </button>
        {user.role === 'admin' && (
          <>
            <button
              className={`nav-btn ${tab === 'users' ? 'active' : ''}`}
              onClick={() => onSelectTab('users')}
            >
              Użytkownicy ({counts.users})
            </button>
            <button
              className={`nav-btn ${tab === 'logs' ? 'active' : ''}`}
              onClick={() => onSelectTab('logs')}
            >
              Logi zapytań ({counts.logs})
            </button>
          </>
        )}
      </nav>
    </aside>
  )
}
