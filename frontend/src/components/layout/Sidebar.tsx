import { Tab, UserInfo } from '../../types'

interface SidebarProps {
  user: UserInfo
  tab: Tab
  counts: {
    documents: number
    tickets: number
    users: number
    logs: number
    unreadTeamMessages: number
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
          Czat AI
        </button>
        <button
          className={tab === 'team_chat' ? 'nav-btn active' : 'nav-btn'}
          onClick={() => onSelectTab('team_chat')}
        >
          Czat zespołu
          {counts.unreadTeamMessages > 0 && (
            <span className="unread-badge">{counts.unreadTeamMessages}</span>
          )}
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

        {/* zakladka uzytkownikow dostepna wylacznie dla uzytkownikow administracyjnych (admin) */}
        {user.role === 'admin' && (
          <button
            className={tab === 'users' ? 'nav-btn active' : 'nav-btn'}
            onClick={() => onSelectTab('users')}
          >
            Użytkownicy ({counts.users})
          </button>
        )}

        {/* logi zapytan dostepne dla administratora oraz dzialu HR (Content Manager) */}
        {(user.role === 'admin' || user.role === 'hr') && (
          <button
            className={tab === 'logs' ? 'nav-btn active' : 'nav-btn'}
            onClick={() => onSelectTab('logs')}
          >
            Logi zapytań ({counts.logs})
          </button>
        )}
      </nav>
    </aside>
  )
}
