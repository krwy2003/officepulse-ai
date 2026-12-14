import { Tab, Theme } from '../../types'

interface TopbarProps {
  tab: Tab
  theme: Theme
  onToggleTheme: () => void
}

// gorny pasek pokazujacy nazwe wybranej sekcji oraz przycisk zmiany motywu
export function Topbar({ tab, theme, onToggleTheme }: TopbarProps) {
  let tytul = 'Czat AI'
  if (tab === 'team_chat') tytul = 'Czat zespołu'
  if (tab === 'documents') tytul = 'Baza wiedzy'
  if (tab === 'tickets') tytul = 'Zgłoszenia'
  if (tab === 'users') tytul = 'Użytkownicy'
  if (tab === 'logs') tytul = 'Logi zapytań'

  return (
    <header className="topbar">
      <h2>{tytul}</h2>
      <button type="button" className="btn secondary sm" onClick={onToggleTheme}>
        {theme === 'dark' ? 'Tryb jasny' : 'Tryb ciemny'}
      </button>
    </header>
  )
}
