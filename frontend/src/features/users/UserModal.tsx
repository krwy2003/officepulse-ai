import { FormEvent } from 'react'

interface UserModalProps {
  mode: 'create' | 'edit'
  username: string
  fullName: string
  email: string
  department: string
  role: 'employee' | 'admin'
  password: string
  error: string
  onChangeUsername: (value: string) => void
  onChangeFullName: (value: string) => void
  onChangeEmail: (value: string) => void
  onChangeDepartment: (value: string) => void
  onChangeRole: (value: 'employee' | 'admin') => void
  onChangePassword: (value: string) => void
  onSave: (e: FormEvent) => void
  onClose: () => void
}

export function UserModal({
  mode,
  username,
  fullName,
  email,
  department,
  role,
  password,
  error,
  onChangeUsername,
  onChangeFullName,
  onChangeEmail,
  onChangeDepartment,
  onChangeRole,
  onChangePassword,
  onSave,
  onClose,
}: UserModalProps) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={onSave}>
        <div className="section-header" style={{ marginBottom: 0 }}>
          <h3>{mode === 'create' ? 'Dodaj użytkownika' : `Edycja: ${username}`}</h3>
          <button className="btn secondary sm" type="button" onClick={onClose}>
            Zamknij
          </button>
        </div>
        <div className="form-grid">
          <div>
            <label className="field-label">Login</label>
            <input
              className="input"
              value={username}
              onChange={(e) => onChangeUsername(e.target.value)}
              disabled={mode === 'edit'}
              required
            />
          </div>
          <div>
            <label className="field-label">Imię i nazwisko</label>
            <input
              className="input"
              value={fullName}
              onChange={(e) => onChangeFullName(e.target.value)}
              required
            />
          </div>
        </div>
        <div className="form-grid">
          <div>
            <label className="field-label">E-mail</label>
            <input
              className="input"
              type="email"
              value={email}
              onChange={(e) => onChangeEmail(e.target.value)}
            />
          </div>
          <div>
            <label className="field-label">Dział</label>
            <input
              className="input"
              value={department}
              onChange={(e) => onChangeDepartment(e.target.value)}
              required
            />
          </div>
        </div>
        <div className="form-grid">
          <div>
            <label className="field-label">Rola</label>
            <select
              className="select"
              value={role}
              onChange={(e) => onChangeRole(e.target.value as 'employee' | 'admin')}
            >
              <option value="employee">employee</option>
              <option value="admin">admin</option>
            </select>
          </div>
          <div>
            <label className="field-label">
              {mode === 'create' ? 'Hasło' : 'Nowe hasło (opcjonalnie)'}
            </label>
            <input
              className="input"
              type="password"
              value={password}
              onChange={(e) => onChangePassword(e.target.value)}
              required={mode === 'create'}
            />
          </div>
        </div>
        {error && <div className="msg-info">{error}</div>}
        <div className="actions-row" style={{ justifyContent: 'flex-end' }}>
          <button className="btn secondary" type="button" onClick={onClose}>
            Anuluj
          </button>
          <button className="btn" type="submit">
            Zapisz
          </button>
        </div>
      </form>
    </div>
  )
}
