import type { DocumentInfo } from '../types'

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''

async function unwrap<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(body.detail ?? `Request failed: ${response.status}`)
  }
  return response.json()
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  const res = await fetch(`${API_BASE}/api/documents`)
  const data = await unwrap<{ documents: DocumentInfo[] }>(res)
  return data.documents
}

export async function uploadDocument(file: File): Promise<string> {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch(`${API_BASE}/api/documents`, { method: 'POST', body: formData })
  const data = await unwrap<{ message: string }>(res)
  return data.message
}

export async function deleteDocument(docId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/documents/${docId}`, { method: 'DELETE' })
  await unwrap<{ message: string }>(res)
}

export function chatSocketUrl(): string {
  if (API_BASE) {
    return API_BASE.replace(/^http/, 'ws') + '/ws/chat'
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}/ws/chat`
}
