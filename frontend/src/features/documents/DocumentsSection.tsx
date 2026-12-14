import { FormEvent, useRef, useState } from 'react'
import { API_BASE, buildAuthHeaders } from '../../api/client'
import { DOCUMENT_CATEGORIES, DocumentDetail, DocumentInfo, UserInfo } from '../../types'
import { EditDocumentModal, ViewDocumentModal } from './DocumentModals'

interface DocumentsSectionProps {
  token: string
  user: UserInfo
  documents: DocumentInfo[]
  onRefresh: () => Promise<void>
}

// sekcja bazy wiedzy: wgrywanie plikow, wyszukiwarka oraz tabela dokumentow z operacjami CRUD
export function DocumentsSection({ token, user, documents, onRefresh }: DocumentsSectionProps) {
  const [docSearch, setDocSearch] = useState('')
  const [docCategoryFilter, setDocCategoryFilter] = useState('all')
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadAuthor, setUploadAuthor] = useState('Administrator IT')
  const [uploadCategory, setUploadCategory] = useState<string>(DOCUMENT_CATEGORIES[0])
  const [uploading, setUploading] = useState(false)
  const [docNotice, setDocNotice] = useState('')
  const plikInputRef = useRef<HTMLInputElement>(null)

  const [viewingDoc, setViewingDoc] = useState<DocumentDetail | null>(null)
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null)
  const [editingDocId, setEditingDocId] = useState<string | null>(null)
  const [formTitle, setFormTitle] = useState('')
  const [formAuthor, setFormAuthor] = useState('')
  const [formCategory, setFormCategory] = useState<string>(DOCUMENT_CATEGORIES[0])
  const [formContent, setFormContent] = useState('')

  // przeslanie pliku (.md, .txt, .pdf) do zindeksowania na serwerze
  const handleUploadSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!uploadFile || uploading) return

    setUploading(true)
    setDocNotice('')

    try {
      const form = new FormData()
      form.append('file', uploadFile)
      if (uploadTitle.trim() !== '') {
        form.append('title', uploadTitle.trim())
      }
      form.append('author', uploadAuthor.trim() || user.username)
      form.append('category', uploadCategory)

      const res = await fetch(`${API_BASE}/documents`, {
        method: 'POST',
        headers: buildAuthHeaders(token),
        body: form,
      })
      const data = await res.json()

      if (!res.ok) {
        setDocNotice(data.detail || 'Błąd podczas indeksowania dokumentu.')
      } else {
        setDocNotice(data.message)
        setUploadFile(null)
        setUploadTitle('')
        // czyscimy pole wyboru pliku po udanym wgraniu, zeby mozna bylo wgrac kolejny plik
        if (plikInputRef.current) {
          plikInputRef.current.value = ''
        }
        await onRefresh()
      }
    } catch {
      setDocNotice('Błąd połączenia z API podczas przesyłania pliku.')
    } finally {
      setUploading(false)
    }
  }

  // pobranie pelnej tresci dokumentu do okna podgladu
  const openViewDoc = async (docId: string) => {
    const res = await fetch(`${API_BASE}/documents/${docId}`, {
      headers: buildAuthHeaders(token),
    })
    if (res.ok) {
      const dane = await res.json()
      setViewingDoc(dane)
    }
  }

  const openCreateModal = () => {
    setModalMode('create')
    setEditingDocId(null)
    setFormTitle('')
    setFormAuthor(user.username)
    setFormCategory(DOCUMENT_CATEGORIES[0])
    setFormContent('')
  }

  // wczytanie danych dokumentu do formularza edycji
  const openEditModal = async (docId: string) => {
    const res = await fetch(`${API_BASE}/documents/${docId}`, {
      headers: buildAuthHeaders(token),
    })
    if (!res.ok) return

    const detail: DocumentDetail = await res.json()
    setModalMode('edit')
    setEditingDocId(detail.id)
    setFormTitle(detail.title)
    setFormAuthor(detail.author)
    setFormCategory(detail.category || DOCUMENT_CATEGORIES[0])
    setFormContent(detail.raw_content)
  }

  // zapis nowego lub edytowanego dokumentu
  const handleSaveModal = async (e: FormEvent) => {
    e.preventDefault()

    if (modalMode === 'create') {
      const res = await fetch(`${API_BASE}/documents/text`, {
        method: 'POST',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          title: formTitle,
          author: formAuthor,
          category: formCategory,
          content: formContent,
        }),
      })
      const data = await res.json()
      if (res.ok) {
        setDocNotice(data.message)
        setModalMode(null)
        await onRefresh()
      } else {
        setDocNotice(data.detail || 'Błąd zapisu dokumentu.')
      }
    } else if (modalMode === 'edit' && editingDocId) {
      const res = await fetch(`${API_BASE}/documents/${editingDocId}`, {
        method: 'PUT',
        headers: buildAuthHeaders(token, { 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          title: formTitle,
          author: formAuthor,
          category: formCategory,
          content: formContent,
        }),
      })
      const data = await res.json()
      if (res.ok) {
        setDocNotice(`Zaktualizowano dokument '${data.title}'.`)
        setModalMode(null)
        await onRefresh()
      } else {
        setDocNotice(data.detail || 'Błąd aktualizacji dokumentu.')
      }
    }
  }

  // usuniecie wybranego dokumentu
  const handleDeleteDoc = async (doc: DocumentInfo) => {
    const potwierdzenie = window.confirm(`Usunąć dokument "${doc.title}"?`)
    if (!potwierdzenie) return

    const res = await fetch(`${API_BASE}/documents/${doc.id}`, {
      method: 'DELETE',
      headers: buildAuthHeaders(token),
    })
    if (res.ok) {
      setDocNotice(`Usunięto dokument '${doc.title}'.`)
      await onRefresh()
    }
  }

  // proste filtrowanie listy dokumentow po kategorii oraz wpisanym tekscie
  const szukanaFraza = docSearch.toLowerCase()
  const filteredDocs: DocumentInfo[] = []
  for (const d of documents) {
    const pasujeKategoria = docCategoryFilter === 'all' || d.category === docCategoryFilter
    const pasujeTekst =
      d.title.toLowerCase().includes(szukanaFraza) ||
      d.filename.toLowerCase().includes(szukanaFraza) ||
      d.author.toLowerCase().includes(szukanaFraza) ||
      d.category.toLowerCase().includes(szukanaFraza)
    if (pasujeKategoria && pasujeTekst) {
      filteredDocs.push(d)
    }
  }

  const czyMozeZarzadzac = user.role === 'admin' || user.role === 'hr'

  return (
    <div className="content">
      {czyMozeZarzadzac && (
        <div className="section-box">
          <div className="section-header">
            <h3>Dodaj dokument</h3>
            <button className="btn secondary sm" type="button" onClick={openCreateModal}>
              Nowy dokument tekstowy
            </button>
          </div>
          <form onSubmit={handleUploadSubmit}>
            <div className="form-grid">
              <input
                ref={plikInputRef}
                className="input"
                type="file"
                accept=".md,.txt,.pdf"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              />
              <input
                className="input"
                placeholder="Tytuł (opcjonalnie)"
                value={uploadTitle}
                onChange={(e) => setUploadTitle(e.target.value)}
              />
              <input
                className="input"
                placeholder="Autor"
                value={uploadAuthor}
                onChange={(e) => setUploadAuthor(e.target.value)}
              />
              <select
                className="select"
                value={uploadCategory}
                onChange={(e) => setUploadCategory(e.target.value)}
              >
                {DOCUMENT_CATEGORIES.map((kat) => (
                  <option key={kat} value={kat}>
                    {kat}
                  </option>
                ))}
              </select>
            </div>
            <button className="btn" type="submit" disabled={!uploadFile || uploading}>
              {uploading ? 'Przesyłanie...' : 'Wgraj plik'}
            </button>
            {docNotice !== '' && <div className="msg-info">{docNotice}</div>}
          </form>
        </div>
      )}

      <div className="section-box">
        <div className="section-header">
          <h3>Lista dokumentów ({filteredDocs.length})</h3>
          <div className="actions-row">
            <select
              className="select"
              style={{ width: 170 }}
              value={docCategoryFilter}
              onChange={(e) => setDocCategoryFilter(e.target.value)}
            >
              <option value="all">Wszystkie kategorie</option>
              {DOCUMENT_CATEGORIES.map((kat) => (
                <option key={kat} value={kat}>
                  {kat}
                </option>
              ))}
            </select>
            <input
              className="input"
              style={{ maxWidth: 220 }}
              placeholder="Szukaj..."
              value={docSearch}
              onChange={(e) => setDocSearch(e.target.value)}
            />
          </div>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Tytuł</th>
              <th>Kategoria</th>
              <th>Plik</th>
              <th>Autor</th>
              <th>Fragmenty</th>
              <th>Aktualizacja</th>
              <th>Akcje</th>
            </tr>
          </thead>
          <tbody>
            {filteredDocs.map((d) => (
              <tr key={d.id}>
                <td>{d.title}</td>
                <td>{d.category}</td>
                <td>{d.filename}</td>
                <td>{d.author}</td>
                <td>{d.chunk_count}</td>
                <td>{new Date(d.updated_at).toLocaleString('pl-PL')}</td>
                <td>
                  <div className="actions-row">
                    <button className="btn secondary sm" onClick={() => void openViewDoc(d.id)}>
                      Podgląd
                    </button>
                    {czyMozeZarzadzac && (
                      <>
                        <button className="btn secondary sm" onClick={() => void openEditModal(d.id)}>
                          Edytuj
                        </button>
                        <button className="btn secondary sm" onClick={() => void handleDeleteDoc(d)}>
                          Usuń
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

      {viewingDoc && <ViewDocumentModal doc={viewingDoc} onClose={() => setViewingDoc(null)} />}

      {modalMode && (
        <EditDocumentModal
          mode={modalMode}
          title={formTitle}
          author={formAuthor}
          category={formCategory}
          content={formContent}
          onChangeTitle={setFormTitle}
          onChangeAuthor={setFormAuthor}
          onChangeCategory={setFormCategory}
          onChangeContent={setFormContent}
          onSave={(e) => void handleSaveModal(e)}
          onClose={() => setModalMode(null)}
        />
      )}
    </div>
  )
}
