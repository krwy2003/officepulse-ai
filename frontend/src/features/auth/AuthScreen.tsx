import { FormEvent, useState } from 'react'
import { API_BASE } from '../../api/client'
import { Theme, UserInfo, UserRole } from '../../types'

interface AuthScreenProps {
  theme: Theme
  onToggleTheme: () => void
  onAuthenticated: (token: string, user: UserInfo) => void
}

// wyrazenia regularne (REGEX) do sprawdzania pol formularza logowania i rejestracji
const REGEX_LOGIN = /^[a-zA-Z0-9_.-]{2,32}$/
const REGEX_HASLO_LOGOWANIE = /^\S{4,64}$/
const REGEX_HASLO_REJESTRACJA = /^(?=.*[a-zA-Z])(?=.*[0-9])\S{6,64}$/
const REGEX_EMAIL = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/
const REGEX_IMIE_NAZWISKO = /^[a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ\s-]{3,80}$/

// prosta funkcja sprawdzajaca krok po kroku poprawnosc adresu email
function sprawdzPoprawnoscEmaila(emailTekst: string): string {
  if (emailTekst === '') {
    return 'Pole e-mail nie może być puste.'
  }
  if (emailTekst.length > 128) {
    return 'Adres e-mail jest za długi (maksymalnie 128 znaków).'
  }
  if (emailTekst.includes(' ')) {
    return 'Adres e-mail nie może zawierać spacji.'
  }
  if (emailTekst.includes('..')) {
    return 'Adres e-mail nie może zawierać dwóch kropek obok siebie.'
  }

  const czesci = emailTekst.split('@')
  if (czesci.length !== 2 || czesci[0] === '' || czesci[1] === '') {
    return 'Podaj poprawny adres e-mail (np. jan.kowalski@firma.pl).'
  }

  const czescLokalna = czesci[0]
  const domena = czesci[1]

  if (czescLokalna.startsWith('.') || czescLokalna.endsWith('.')) {
    return 'Nazwa przed znakiem @ nie może zaczynać ani kończyć się kropką.'
  }
  if (!domena.includes('.') || domena.startsWith('.') || domena.endsWith('.')) {
    return 'Domena w adresie e-mail ma nieprawidłowy format.'
  }

  const czlonyDomeny = domena.split('.')
  for (let i = 0; i < czlonyDomeny.length; i++) {
    const czlon = czlonyDomeny[i]
    if (czlon === '' || czlon.startsWith('-') || czlon.endsWith('-')) {
      return 'Domena w adresie e-mail ma nieprawidłowy format.'
    }
  }

  if (!REGEX_EMAIL.test(emailTekst)) {
    return 'Podaj poprawny adres e-mail (np. jan.kowalski@firma.pl).'
  }

  return ''
}

// ekran logowania i rejestracji konta
export function AuthScreen({ theme, onToggleTheme, onAuthenticated }: AuthScreenProps) {
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')

  // stany dla formularza logowania
  const [loginUser, setLoginUser] = useState('')
  const [loginPass, setLoginPass] = useState('')

  // stany dla formularza rejestracji
  const [regUsername, setRegUsername] = useState('')
  const [regFullName, setRegFullName] = useState('')
  const [regEmail, setRegEmail] = useState('')
  const [regRole, setRegRole] = useState<UserRole>('employee')
  const [regDept, setRegDept] = useState('Engineering')
  const [regPass, setRegPass] = useState('')

  const [authError, setAuthError] = useState('')
  const [authBusy, setAuthBusy] = useState(false)

  // obsluga wyslania formularza logowania razem z walidacja regex
  const handleLoginSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (authBusy) return
    setAuthError('')

    const czystyLogin = loginUser.trim()

    if (!REGEX_LOGIN.test(czystyLogin)) {
      setAuthError('Login musi mieć od 2 do 32 znaków i może zawierać tylko litery, cyfry oraz znaki . _ -')
      return
    }

    if (!REGEX_HASLO_LOGOWANIE.test(loginPass)) {
      setAuthError('Hasło musi mieć co najmniej 4 znaki i nie może zawierać spacji.')
      return
    }

    setAuthBusy(true)
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: czystyLogin, password: loginPass }),
      })
      const data = await res.json()

      if (!res.ok) {
        if (typeof data.detail === 'string') {
          setAuthError(data.detail)
        } else {
          setAuthError('Błąd logowania. Sprawdź wpisane dane.')
        }
        return
      }

      onAuthenticated(data.access_token, data.user)
    } catch {
      setAuthError('Błąd połączenia z serwerem. Upewnij się, że backend działa.')
    } finally {
      setAuthBusy(false)
    }
  }

  // obsluga wyslania formularza rejestracji razem z walidacja kazdego pola
  const handleRegisterSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (authBusy) return
    setAuthError('')

    const czystyLogin = regUsername.trim()
    const czysteImie = regFullName.trim()
    const czystyEmail = regEmail.trim().toLowerCase()

    if (!REGEX_LOGIN.test(czystyLogin)) {
      setAuthError('Login musi mieć od 2 do 32 znaków i może zawierać tylko litery, cyfry oraz znaki . _ -')
      return
    }

    if (!REGEX_IMIE_NAZWISKO.test(czysteImie) || czysteImie.startsWith('-') || czysteImie.endsWith('-') || czysteImie.includes('--')) {
      setAuthError('Imię i nazwisko może zawierać tylko litery, spacje i myślnik (min. 3 znaki).')
      return
    }

    const bladEmaila = sprawdzPoprawnoscEmaila(czystyEmail)
    if (bladEmaila !== '') {
      setAuthError(bladEmaila)
      return
    }

    if (!REGEX_HASLO_REJESTRACJA.test(regPass)) {
      setAuthError('Hasło musi mieć min. 6 znaków (bez spacji) oraz zawierać przynajmniej jedną literę i jedną cyfrę.')
      return
    }

    setAuthBusy(true)
    try {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: czystyLogin,
          full_name: czysteImie,
          email: czystyEmail,
          role: regRole,
          department: regDept.trim(),
          password: regPass,
        }),
      })
      const data = await res.json()

      if (!res.ok) {
        if (typeof data.detail === 'string') {
          setAuthError(data.detail)
        } else {
          setAuthError('Rejestracja nie powiodła się. Sprawdź poprawność pól.')
        }
        return
      }

      onAuthenticated(data.access_token, data.user)
    } catch {
      setAuthError('Błąd połączenia z serwerem. Upewnij się, że backend działa.')
    } finally {
      setAuthBusy(false)
    }
  }

  return (
    <div className="login-wrapper">
      <div className="login-box">
        <div className="section-header" style={{ marginBottom: 0 }}>
          <h1 className="app-title">OfficePulse AI</h1>
          <button type="button" className="btn secondary sm" onClick={onToggleTheme}>
            {theme === 'dark' ? 'Tryb jasny' : 'Tryb ciemny'}
          </button>
        </div>

        {/* przelacznik miedzy logowaniem a rejestracja */}
        <div className="auth-tabs">
          <button
            type="button"
            className={authMode === 'login' ? 'btn' : 'btn secondary'}
            onClick={() => {
              setAuthMode('login')
              setAuthError('')
            }}
          >
            Logowanie
          </button>
          <button
            type="button"
            className={authMode === 'register' ? 'btn' : 'btn secondary'}
            onClick={() => {
              setAuthMode('register')
              setAuthError('')
            }}
          >
            Rejestracja
          </button>
        </div>

        {/* komunikat bledu jesli walidacja regex lub logowanie w bazie nie przejdzie */}
        {authError !== '' && <div className="error-alert">{authError}</div>}

        {authMode === 'login' ? (
          <form noValidate onSubmit={handleLoginSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div>
              <label className="field-label">Nazwa użytkownika</label>
              <input
                className="input"
                placeholder="np. pracownik lub admin"
                value={loginUser}
                onChange={(e) => setLoginUser(e.target.value)}
              />
            </div>
            <div>
              <label className="field-label">Hasło</label>
              <input
                className="input"
                type="password"
                value={loginPass}
                onChange={(e) => setLoginPass(e.target.value)}
              />
            </div>
            <button className="btn" type="submit" disabled={authBusy}>
              {authBusy ? 'Logowanie...' : 'Zaloguj'}
            </button>
          </form>
        ) : (
          <form noValidate onSubmit={handleRegisterSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div>
              <label className="field-label">Login (2-32 znaki: litery, cyfry, . _ -)</label>
              <input
                className="input"
                placeholder="np. jkowalski"
                value={regUsername}
                onChange={(e) => setRegUsername(e.target.value)}
              />
            </div>
            <div>
              <label className="field-label">Imię i nazwisko</label>
              <input
                className="input"
                placeholder="np. Jan Kowalski"
                value={regFullName}
                onChange={(e) => setRegFullName(e.target.value)}
              />
            </div>
            <div>
              <label className="field-label">E-mail</label>
              <input
                className="input"
                type="text"
                placeholder="np. jan.kowalski@firma.pl"
                value={regEmail}
                onChange={(e) => setRegEmail(e.target.value)}
              />
            </div>
            <div>
              <label className="field-label">Grupa użytkowników</label>
              <select
                className="select"
                value={regRole}
                onChange={(e) => setRegRole(e.target.value as UserRole)}
              >
                <option value="employee">Pracownik / Inżynier</option>
                <option value="hr">HR / Content Manager</option>
                <option value="admin">Administrator IT</option>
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
              <label className="field-label">Hasło (min. 6 znaków, litera i cyfra)</label>
              <input
                className="input"
                type="password"
                value={regPass}
                onChange={(e) => setRegPass(e.target.value)}
              />
            </div>
            <button className="btn" type="submit" disabled={authBusy}>
              {authBusy ? 'Rejestracja...' : 'Zarejestruj'}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
