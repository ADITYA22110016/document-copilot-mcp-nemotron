import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { deleteDocument, listDocuments, uploadDocument } from '../lib/api'
import { useAppStore } from '../store/useAppStore'
import { Button } from './ui/Button'
import { GlassPanel } from './ui/GlassPanel'

export function DocumentSidebar() {
  const documents = useAppStore((s) => s.documents)
  const setDocuments = useAppStore((s) => s.setDocuments)
  const [uploading, setUploading] = useState(false)
  const [error, setErrorMsg] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  async function refresh() {
    try {
      setDocuments(await listDocuments())
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : String(e))
    }
  }

  useEffect(() => {
    refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setErrorMsg(null)
    try {
      await uploadDocument(file)
      await refresh()
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err))
    } finally {
      setUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  async function handleDelete(docId: string) {
    await deleteDocument(docId)
    await refresh()
  }

  return (
    <GlassPanel className="flex h-full flex-col p-5">
      <h2 className="mb-1 text-sm font-semibold tracking-wide text-gray-300 uppercase">Documents</h2>
      <p className="mb-4 text-xs text-gray-500">
        PDF, Markdown, or text — indexed via the <code className="text-indigo-300">ingest_document</code> MCP tool.
      </p>

      <label className="mb-4 block cursor-pointer rounded-lg border border-dashed border-white/15 px-4 py-6 text-center text-xs text-gray-400 transition-colors hover:border-indigo-400/50 hover:text-indigo-300">
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.txt,.md"
          className="hidden"
          onChange={handleFileChange}
          disabled={uploading}
        />
        {uploading ? 'Indexing…' : 'Click to upload a document'}
      </label>

      {error && <p className="mb-3 text-xs text-red-400">{error}</p>}

      <div className="flex-1 space-y-2 overflow-y-auto">
        {documents.length === 0 && <p className="text-xs text-gray-500">No documents indexed yet.</p>}
        {documents.map((doc) => (
          <div key={doc.doc_id} className="flex items-center justify-between rounded-lg bg-white/5 px-3 py-2 text-xs">
            <div>
              <div className="font-medium text-gray-200">{doc.source}</div>
              <div className="text-gray-500">{doc.chunk_count} chunks</div>
            </div>
            <Button variant="danger" className="px-2 py-1" onClick={() => handleDelete(doc.doc_id)}>
              ✕
            </Button>
          </div>
        ))}
      </div>
    </GlassPanel>
  )
}
