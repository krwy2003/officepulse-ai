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

// boczny pasek nawigacji z nazwa uzytkownika, przyciskiem wylogowania i zakladkami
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
        <button className={tab === 'chat' ? 'nav-btn active' : 'nav-btn'} onClick={() => onSelectTab('chat')}>
          Czat
        </button>
        <button
          className={tab === 'documents' ? 'nav-btn active' : 'nav-btn'}
          onClick={() => onSelectTab('documents')}
        >
          Baza wiedzy ({counts.documents})
        </button>
        <button
          className={tab === 'tickets' ? 'nav-btn active' : 'nav-btn'}
          onClick={() => onSelectTab('tickets')}
        >
          Zgłoszenia ({counts.tickets})
        </button>

        {/* zakladki widoczne tylko dla administratora IT / HR */}
        {user.role === 'admin' && (
          <>
            <button
              className={tab === 'users' ? 'nav-btn active' : 'nav-btn'}
              onClick={() => onSelectTab('users')}
            >
              Użytkownicy ({counts.users})
            </button>
            <button
              className={tab === 'logs' ? 'nav-btn active' : 'nav-btn'}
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
