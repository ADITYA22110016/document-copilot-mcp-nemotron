import { create } from 'zustand'
import type { AgentStep, ChatMessage, DocumentInfo } from '../types'

function newId(): string {
  return Math.random().toString(36).slice(2, 10)
}

interface AppState {
  messages: ChatMessage[]
  documents: DocumentInfo[]
  connected: boolean
  pulseKey: number

  setDocuments: (docs: DocumentInfo[]) => void
  setConnected: (connected: boolean) => void
  addUserMessage: (content: string) => string
  startAssistantMessage: () => string
  appendAssistantChunk: (id: string, text: string) => void
  addAgentStep: (id: string, step: AgentStep) => void
  finalizeAssistantMessage: (id: string, answer: string) => void
  setError: (id: string, message: string) => void
  triggerPulse: () => void
}

export const useAppStore = create<AppState>((set) => ({
  messages: [],
  documents: [],
  connected: false,
  pulseKey: 0,

  setDocuments: (documents) => set({ documents }),
  setConnected: (connected) => set({ connected }),

  addUserMessage: (content) => {
    const id = newId()
    set((state) => ({
      messages: [...state.messages, { id, role: 'user', content }],
    }))
    return id
  },

  startAssistantMessage: () => {
    const id = newId()
    set((state) => ({
      messages: [...state.messages, { id, role: 'assistant', content: '', steps: [], streaming: true }],
    }))
    return id
  },

  appendAssistantChunk: (id, text) =>
    set((state) => ({
      messages: state.messages.map((m) => (m.id === id ? { ...m, content: m.content + text } : m)),
    })),

  addAgentStep: (id, step) =>
    set((state) => ({
      messages: state.messages.map((m) =>
        m.id === id ? { ...m, steps: [...(m.steps ?? []), step] } : m,
      ),
    })),

  finalizeAssistantMessage: (id, answer) =>
    set((state) => ({
      messages: state.messages.map((m) =>
        m.id === id ? { ...m, content: answer, streaming: false } : m,
      ),
    })),

  setError: (id, message) =>
    set((state) => ({
      messages: state.messages.map((m) =>
        m.id === id ? { ...m, content: `Error: ${message}`, streaming: false } : m,
      ),
    })),

  triggerPulse: () => set((state) => ({ pulseKey: state.pulseKey + 1 })),
}))
