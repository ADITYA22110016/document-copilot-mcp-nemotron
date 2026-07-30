export interface DocumentInfo {
  source: string
  doc_id: string
  chunk_count: number
}

export interface AgentStep {
  tool: string
  arguments: Record<string, unknown>
  observation: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  steps?: AgentStep[]
  streaming?: boolean
}

// Wire events sent by the backend over /ws/chat, matching backend/streaming_agent.py
export type ServerEvent =
  | { type: 'tool_call'; tool: string; arguments: Record<string, unknown> }
  | { type: 'tool_result'; tool: string; observation: string }
  | { type: 'answer_start' }
  | { type: 'answer_chunk'; text: string }
  | { type: 'answer_done'; answer: string }
  | { type: 'error'; message: string }
