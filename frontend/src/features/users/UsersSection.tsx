import { FormEvent, useState } from 'react'
import { API_BASE, buildAuthHeaders } from '../../api/client'
import { UserInfo } from '../../types'
import { UserModal } from './UserModal'

interface UsersSectionProps {
  token: string
  currentUser: UserInfo
  users: UserInfo[]
  onRefresh: () => Promise<void>
}

// zarzadzanie kontami uzytkownikow w panelu administratora (CRUD)
export function UsersSection({ token, currentUser, users, onRefresh }: UsersSectionProps) {
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null)
  const [editingUserId, setEditingUserId] = useState<string | null>(null)
  const [username, setUsername] = useState('')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [department, setDepartment] = useState('Engineering')
  const [role, setRole] = useState<'employee' | 'admin'>('employee')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const openCreateModal = () => {
    setModalMode('create')
    setEditingUserId(null)
    setUsername('')
    setFullName('')
    setEmail('')
    setDepartment('Engineering')
    setRole('employee')
    setPassword('')
    setError('')
  }

  const openEditModal = (u: UserInfo) => {
    setModalMode('edit')
    setEditingUserId(u.id)
    setUsername(u.username)
    setFullName(u.full_name)
    setEmail(u.email || '')
    setDepartment(u.department)
    setRole(u.role)
    setPassword('')
    setError('')
  }

  // zapis nowego lub edytowanego uzytkownika z obsluga komunikatow bledow i duplikatow
  const handleSaveModal = async (e: FormEvent) => {
    e.preventDefault()
    if (saving) return
    setError('')

    const czystyLogin = username.trim()
    const czysteImie = fullName.trim()
    const czystyEmail = email.trim().toLowerCase()
    const czystyDzial = department.trim()

    if (czystyEmail === '') {
      setError('Pole e-mail nie może być puste.')
      return
    }

    // sprawdzamy w petli po zaladowanej liscie czy email nie jest juz zajety przez kogos innego
    for (let i = 0; i < users.length; i++) {
      const istniejacy = users[i]
      if (modalMode === 'create' && istniejacy.username.toLowerCase() === czystyLogin.toLowerCase()) {
        setError('Użytkownik o podanym loginie już istnieje.')
        return
      }
      const istniejacyEmail = (istniejacy.email || '').trim().toLowerCase()
      if (istniejacyEmail !== '' && istniejacyEmail === czystyEmail) {
        if (modalMode === 'create' || istniejacy.id !== editingUserId) {
          setError('Użytkownik o podanym adresie e-mail już istnieje.')
          return
        }
      }
    }

    setSaving(true)
    try {
      if (modalMode === 'create') {
        const res = await fetch(`${API_BASE}/users`, {
          method: 'POST',
          headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
          body: JSON.stringify({
            username: czystyLogin,
            full_name: czysteImie,
            email: czystyEmail,
            department: czystyDzial,
            role,
            password,
          }),
        })
        const data = await res.json()
        if (!res.ok) {
          setError(typeof data.detail === 'string' ? data.detail : 'Błąd tworzenia użytkownika.')
          return
        }
        setModalMode(null)
        await onRefresh()
      } else if (modalMode === 'edit' && editingUserId) {
        const dane: Record<string, string> = {
          full_name: czysteImie,
          email: czystyEmail,
          department: czystyDzial,
          role,
        }
        if (password.trim() !== '') {
          dane.password = password.trim()
        }

        const res = await fetch(`${API_BASE}/users/${editingUserId}`, {
          method: 'PUT',
          headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
          body: JSON.stringify(dane),
        })
        const data = await res.json()
        if (!res.ok) {
          setError(typeof data.detail === 'string' ? data.detail : 'Błąd edycji użytkownika.')
          return
        }
        setModalMode(null)
        await onRefresh()
      }
    } catch {
      setError('Błąd połączenia z serwerem.')
    } finally {
      setSaving(false)
    }
  }

  // usuniecie wybranego uzytkownika
  const handleDeleteUser = async (u: UserInfo) => {
    if (!window.confirm(`Usunąć konto "${u.username}"?`)) return
    const res = await fetch(`${API_BASE}/users/${u.id}`, {
      method: 'DELETE',
      headers: buildAuthHeaders(token),
    })
    if (res.ok) await onRefresh()
  }

  return (
    <div className="content">
      <div className="section-box">
        <div className="section-header">
          <h3>Użytkownicy ({users.length})</h3>
          <button className="btn sm" onClick={openCreateModal}>
            Dodaj użytkownika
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
              <th>Akcje</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>{u.username}</td>
                <td>{u.full_name}</td>
                <td>{u.email || '—'}</td>
                <td>{u.department}</td>
                <td>{u.role}</td>
                <td>
                  <div className="actions-row">
                    <button className="btn secondary sm" onClick={() => openEditModal(u)}>
                      Edytuj
                    </button>
                    {u.username.toLowerCase() !== currentUser.username.toLowerCase() && (
                      <button className="btn secondary sm" onClick={() => void handleDeleteUser(u)}>
                        Usuń
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {modalMode && (
        <UserModal
          mode={modalMode}
          username={username}
          fullName={fullName}
          email={email}
          department={department}
          role={role}
          password={password}
          error={error}
          onChangeUsername={setUsername}
          onChangeFullName={setFullName}
          onChangeEmail={setEmail}
          onChangeDepartment={setDepartment}
          onChangeRole={setRole}
          onChangePassword={setPassword}
          onSave={(e) => void handleSaveModal(e)}
          onClose={() => setModalMode(null)}
        />
      )}
    </div>
  )
}
