import { useEffect, useState } from 'react'
import { useAuth0 } from '@auth0/auth0-react'
import { createParkingDocument, listParkingDocuments, updateParkingDocument } from '../api/parkingKnowledge.js'

const pageSize = 20
const maxDocumentBytes = 8000

export default function ParkingKnowledgePage() {
  const { getAccessTokenSilently } = useAuth0()
  const [documents, setDocuments] = useState([])
  const [offset, setOffset] = useState(0)
  const [reload, setReload] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [draft, setDraft] = useState(null)
  const [isSaving, setIsSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller

    async function loadDocuments() {
      setIsLoading(true)
      setLoadError('')
      try {
        const accessToken = await getAccessTokenSilently()
        const result = await listParkingDocuments({
          accessToken, signal, offset, limit: pageSize + 1,
        })
        if (!signal.aborted) setDocuments(result)
      } catch (error) {
        if (!signal.aborted) setLoadError(error.message)
      } finally {
        if (!signal.aborted) setIsLoading(false)
      }
    }

    loadDocuments()
    return () => controller.abort()
  }, [getAccessTokenSilently, offset, reload])

  const isCreating = draft?.id === null

  function openForm(document) {
    setDraft({
      id: document?.id ?? null,
      title: document?.title ?? '',
      content: document?.content ?? '',
    })
    setSaveError('')
    setNotice('')
  }

  async function saveDocument(event) {
    event.preventDefault()
    if (isSaving) return

    const title = draft.title.trim()
    const content = draft.content.trim()
    if (!title || !content) {
      setSaveError('Enter a title and content.')
      return
    }
    if (new TextEncoder().encode(`${title}\n\n${content}`).length > maxDocumentBytes) {
      setSaveError('Title and content together must fit within 8,000 UTF-8 bytes.')
      return
    }

    setIsSaving(true)
    setSaveError('')
    try {
      const accessToken = await getAccessTokenSilently()
      if (isCreating) {
        const created = await createParkingDocument({ title, content }, { accessToken })
        setNotice(`Added “${created.title}”.`)
        setReload((current) => current + 1)
      } else {
        const updated = await updateParkingDocument(draft.id, { title, content }, { accessToken })
        setDocuments((current) => current.map((document) => document.id === updated.id ? updated : document))
        setNotice(`Saved “${updated.title}”.`)
      }
      setDraft(null)
    } catch (error) {
      setSaveError(error.message)
    } finally {
      setIsSaving(false)
    }
  }

  const documentForm = draft && (
    <form className="knowledge-form" onSubmit={saveDocument}>
      <label>
        Title
        <input
          autoFocus
          required
          maxLength={200}
          readOnly={isSaving}
          value={draft.title}
          onChange={(event) => setDraft({ ...draft, title: event.target.value })}
        />
      </label>
      <label>
        Content
        <textarea
          required
          rows={8}
          readOnly={isSaving}
          value={draft.content}
          onChange={(event) => setDraft({ ...draft, content: event.target.value })}
        />
      </label>
      {saveError && <p className="knowledge-form__error" role="alert">{saveError}</p>}
      <div className="auth-actions">
        <button className="auth-button auth-button--primary" disabled={isSaving}>
          {isSaving ? 'Saving…' : isCreating ? 'Add document' : 'Save changes'}
        </button>
        <button type="button" className="auth-button" disabled={isSaving} onClick={() => setDraft(null)}>
          Cancel
        </button>
      </div>
    </form>
  )

  return (
    <main className="main-content">
      <div className="container">
        <header className="page-intro">
          <h1>Parking knowledge</h1>
        </header>

        <section className="data-card" aria-labelledby="parking-documents-title" aria-busy={isLoading}>
          <div className="data-card__header">
            <h2 id="parking-documents-title">Parking documents</h2>
            <button className="auth-button auth-button--primary" disabled={Boolean(draft)} onClick={() => openForm()}>
              Add document
            </button>
          </div>
          <div className="data-card__body">
            {notice && <p className="knowledge-notice" role="status">{notice}</p>}
            {isCreating && <div className="knowledge-document">{documentForm}</div>}
            {isLoading && <div className="message-state" role="status">Loading parking documents…</div>}
            {!isLoading && loadError && (
              <div className="message-state message-state--error" role="alert">
                <p>Could not load parking documents. {loadError}</p>
                <button className="auth-button" onClick={() => setReload((current) => current + 1)}>
                  Retry
                </button>
              </div>
            )}
            {!isLoading && !loadError && (
              <>
                {!documents.length && <p className="message-state">No parking documents found.</p>}
                {documents.slice(0, pageSize).map((document) => (
                  <article key={document.id} className="knowledge-document">
                    <div className="knowledge-document__header">
                      <h3>{document.title}</h3>
                      {draft?.id !== document.id && (
                        <button
                          className="auth-button"
                          aria-label={`Edit ${document.title}`}
                          disabled={Boolean(draft)}
                          onClick={() => openForm(document)}
                        >
                          Edit
                        </button>
                      )}
                    </div>
                    {draft?.id === document.id ? (
                      documentForm
                    ) : <p className="knowledge-document__content">{document.content}</p>}
                  </article>
                ))}
                {(offset > 0 || documents.length > pageSize) && (
                  <nav className="knowledge-pagination" aria-label="Document pages">
                    <button className="auth-button" disabled={offset === 0 || Boolean(draft)} onClick={() => {
                      setNotice('')
                      setOffset(offset - pageSize)
                    }}>Previous</button>
                    <span>Page {offset / pageSize + 1}</span>
                    <button className="auth-button" disabled={documents.length <= pageSize || Boolean(draft)} onClick={() => {
                      setNotice('')
                      setOffset(offset + pageSize)
                    }}>Next</button>
                  </nav>
                )}
              </>
            )}
          </div>
        </section>
      </div>
    </main>
  )
}
