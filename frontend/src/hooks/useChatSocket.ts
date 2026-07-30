import { useCallback, useEffect, useRef } from 'react'
import { chatSocketUrl } from '../lib/api'
import { useAppStore } from '../store/useAppStore'
import type { ServerEvent } from '../types'

export function useChatSocket() {
  const wsRef = useRef<WebSocket | null>(null)
  const currentAssistantId = useRef<string | null>(null)
  const pendingTool = useRef<{ tool: string; arguments: Record<string, unknown> } | null>(null)

  const setConnected = useAppStore((s) => s.setConnected)
  const startAssistantMessage = useAppStore((s) => s.startAssistantMessage)
  const appendAssistantChunk = useAppStore((s) => s.appendAssistantChunk)
  const addAgentStep = useAppStore((s) => s.addAgentStep)
  const finalizeAssistantMessage = useAppStore((s) => s.finalizeAssistantMessage)
  const setError = useAppStore((s) => s.setError)
  const triggerPulse = useAppStore((s) => s.triggerPulse)

  useEffect(() => {
    const ws = new WebSocket(chatSocketUrl())
    wsRef.current = ws

    ws.onopen = () => setConnected(true)
    ws.onclose = () => setConnected(false)
    ws.onerror = () => setConnected(false)

    ws.onmessage = (event) => {
      const data: ServerEvent = JSON.parse(event.data)
      const id = currentAssistantId.current

      switch (data.type) {
        case 'tool_call':
          pendingTool.current = { tool: data.tool, arguments: data.arguments }
          triggerPulse()
          break
        case 'tool_result':
          if (id) {
            addAgentStep(id, {
              tool: data.tool,
              arguments: pendingTool.current?.arguments ?? {},
              observation: data.observation,
            })
          }
          break
        case 'answer_chunk':
          if (id) appendAssistantChunk(id, data.text)
          break
        case 'answer_done':
          if (id) finalizeAssistantMessage(id, data.answer)
          currentAssistantId.current = null
          break
        case 'error':
          if (id) setError(id, data.message)
          currentAssistantId.current = null
          break
      }
    }

    return () => ws.close()
  }, [setConnected, appendAssistantChunk, addAgentStep, finalizeAssistantMessage, setError, triggerPulse])

  const sendMessage = useCallback(
    (content: string, history: { role: string; content: string }[]) => {
      const id = startAssistantMessage()
      currentAssistantId.current = id
      wsRef.current?.send(JSON.stringify({ content, history }))
    },
    [startAssistantMessage],
  )

  return { sendMessage }
}
