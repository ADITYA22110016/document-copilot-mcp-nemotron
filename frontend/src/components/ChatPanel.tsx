import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useChatSocket } from '../hooks/useChatSocket'
import { useAppStore } from '../store/useAppStore'
import { MessageBubble } from './MessageBubble'
import { Button } from './ui/Button'
import { GlassPanel } from './ui/GlassPanel'

export function ChatPanel() {
  const messages = useAppStore((s) => s.messages)
  const addUserMessage = useAppStore((s) => s.addUserMessage)
  const connected = useAppStore((s) => s.connected)
  const { sendMessage } = useChatSocket()
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const content = input.trim()
    if (!content) return

    const history = messages.filter((m) => !m.streaming).map((m) => ({ role: m.role, content: m.content }))

    // History is captured before the new question is appended, so the backend
    // receives it once (as the current message), not twice.
    addUserMessage(content)
    sendMessage(content, history)
    setInput('')
  }

  return (
    <GlassPanel className="flex h-full flex-col p-5">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold tracking-wide text-gray-300 uppercase">Chat</h2>
        <span className={`flex items-center gap-1.5 text-xs ${connected ? 'text-emerald-400' : 'text-gray-500'}`}>
          <span className={`h-1.5 w-1.5 rounded-full ${connected ? 'bg-emerald-400' : 'bg-gray-600'}`} />
          {connected ? 'Connected' : 'Connecting…'}
        </span>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto pr-1">
        {messages.length === 0 && (
          <p className="mt-10 text-center text-sm text-gray-500">Ask a question about your documents.</p>
        )}
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSubmit} className="mt-4 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a question about your documents…"
          className="flex-1 rounded-lg border border-white/10 bg-white/5 px-4 py-2.5 text-sm text-gray-100 placeholder-gray-500 outline-none focus:border-indigo-400/50"
        />
        <Button type="submit" disabled={!connected || !input.trim()}>
          Send
        </Button>
      </form>
    </GlassPanel>
  )
}
