import { FormEvent } from 'react'
import { DOCUMENT_CATEGORIES, DocumentDetail } from '../../types'

interface ViewDocumentModalProps {
  doc: DocumentDetail
  onClose: () => void
}

// okienko do podgladu pelnej tresci dokumentu i jego podzialu na fragmenty
export function ViewDocumentModal({ doc, onClose }: ViewDocumentModalProps) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="section-header" style={{ marginBottom: 0 }}>
          <h3>{doc.title}</h3>
          <button className="btn secondary sm" onClick={onClose}>
            Zamknij
          </button>
        </div>

        <div className="msg-info">
          Plik: {doc.filename} | Kategoria: {doc.category} | Autor: {doc.author} | Fragmenty: {doc.chunk_count}
        </div>

        <div>
          <div className="field-label">Treść:</div>
          <div className="pre-box">{doc.raw_content}</div>
        </div>

        <div>
          <div className="field-label">Fragmenty w bazie wektorowej ({doc.chunks.length}):</div>
          <div className="pre-box">
            {doc.chunks.map((c) => `#${c.chunk_index + 1}: ${c.content}`).join('\n\n---\n\n')}
          </div>
        </div>
      </div>
    </div>
  )
}

interface EditDocumentModalProps {
  mode: 'create' | 'edit'
  title: string
  author: string
  category: string
  content: string
  onChangeTitle: (value: string) => void
  onChangeAuthor: (value: string) => void
  onChangeCategory: (value: string) => void
  onChangeContent: (value: string) => void
  onSave: (e: FormEvent) => void
  onClose: () => void
}

// okienko formularza do tworzenia nowego dokumentu tekstowego albo edycji istniejacego
export function EditDocumentModal({
  mode,
  title,
  author,
  category,
  content,
  onChangeTitle,
  onChangeAuthor,
  onChangeCategory,
  onChangeContent,
  onSave,
  onClose,
}: EditDocumentModalProps) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={onSave}>
        <div className="section-header" style={{ marginBottom: 0 }}>
          <h3>{mode === 'create' ? 'Nowy dokument' : 'Edycja dokumentu'}</h3>
          <button className="btn secondary sm" type="button" onClick={onClose}>
            Zamknij
          </button>
        </div>

        <div className="form-grid">
          <div>
            <label className="field-label">Tytuł</label>
            <input
              className="input"
              value={title}
              onChange={(e) => onChangeTitle(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="field-label">Autor</label>
            <input
              className="input"
              value={author}
              onChange={(e) => onChangeAuthor(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="field-label">Kategoria / dział</label>
            <select
              className="select"
              value={category}
              onChange={(e) => onChangeCategory(e.target.value)}
            >
              {DOCUMENT_CATEGORIES.map((kat) => (
                <option key={kat} value={kat}>
                  {kat}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="field-label">Treść</label>
          <textarea
            className="textarea"
            style={{ minHeight: 200 }}
            value={content}
            onChange={(e) => onChangeContent(e.target.value)}
            required
          />
        </div>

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
