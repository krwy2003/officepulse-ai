import { Tab, Theme } from '../../types'

interface TopbarProps {
  tab: Tab
  theme: Theme
  onToggleTheme: () => void
}

const TAB_TITLES: Record<Tab, string> = {
  chat: 'Czat',
  documents: 'Baza wiedzy',
  tickets: 'Zgłoszenia',
  users: 'Użytkownicy',
  logs: 'Logi zapytań',
}

export function Topbar({ tab, theme, onToggleTheme }: TopbarProps) {
  return (
    <header className="topbar">
      <h2>{TAB_TITLES[tab]}</h2>
      <button type="button" className="btn secondary sm" onClick={onToggleTheme}>
        {theme === 'dark' ? 'Tryb jasny' : 'Tryb ciemny'}
      </button>
    </header>
  )
}
