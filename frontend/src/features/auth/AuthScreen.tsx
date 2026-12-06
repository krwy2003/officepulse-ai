import { FormEvent, useState } from 'react'
import { API_BASE } from '../../api/client'
import { Theme, UserInfo } from '../../types'

interface AuthScreenProps {
  theme: Theme
  onToggleTheme: () => void
  onAuthenticated: (token: string, user: UserInfo) => void
}

export function AuthScreen({ theme, onToggleTheme, onAuthenticated }: AuthScreenProps) {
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

  const handleLoginSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setAuthBusy(true)
    setAuthError('')
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: loginUser, password: loginPass }),
      })
      const data = await res.json()
      if (!res.ok) {
        setAuthError(data.detail || 'Nieprawidłowe dane logowania.')
        return
      }
      onAuthenticated(data.access_token, data.user)
    } catch {
      setAuthError('Nie udało się połączyć z serwerem API.')
    } finally {
      setAuthBusy(false)
    }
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
      onAuthenticated(data.access_token, data.user)
    } catch {
      setAuthError('Nie udało się połączyć z serwerem API.')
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

        <div className="auth-tabs">
          <button
            type="button"
            className={`btn ${authMode === 'login' ? '' : 'secondary'}`}
            onClick={() => {
              setAuthMode('login')
              setAuthError('')
            }}
          >
            Logowanie
          </button>
          <button
            type="button"
            className={`btn ${authMode === 'register' ? '' : 'secondary'}`}
            onClick={() => {
              setAuthMode('register')
              setAuthError('')
            }}
          >
            Rejestracja
          </button>
        </div>

        {authMode === 'login' ? (
          <form onSubmit={handleLoginSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div>
              <label className="field-label">Nazwa użytkownika</label>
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
                value={loginPass}
                onChange={(e) => setLoginPass(e.target.value)}
                required
              />
            </div>
            {authError && <div className="msg-info">{authError}</div>}
            <button className="btn" type="submit" disabled={authBusy}>
              {authBusy ? 'Logowanie...' : 'Zaloguj'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleRegisterSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div>
              <label className="field-label">Login</label>
              <input
                className="input"
                value={regUsername}
                onChange={(e) => setRegUsername(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="field-label">Imię i nazwisko</label>
              <input
                className="input"
                value={regFullName}
                onChange={(e) => setRegFullName(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="field-label">E-mail</label>
              <input
                className="input"
                type="email"
                value={regEmail}
                onChange={(e) => setRegEmail(e.target.value)}
              />
            </div>
            <div>
              <label className="field-label">Grupa użytkowników</label>
              <select
                className="select"
                value={regRole}
                onChange={(e) => setRegRole(e.target.value as 'employee' | 'admin')}
              >
                <option value="employee">Pracownik / Inżynier</option>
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
              <label className="field-label">Hasło</label>
              <input
                className="input"
                type="password"
                value={regPass}
                onChange={(e) => setRegPass(e.target.value)}
                required
              />
            </div>
            {authError && <div className="msg-info">{authError}</div>}
            <button className="btn" type="submit" disabled={authBusy}>
              {authBusy ? 'Rejestracja...' : 'Zarejestruj'}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
