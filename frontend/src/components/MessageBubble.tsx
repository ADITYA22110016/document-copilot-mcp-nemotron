import { motion } from 'framer-motion'
import ReactMarkdown from 'react-markdown'
import type { ChatMessage } from '../types'
import { AgentTrace } from './AgentTrace'

export function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === 'user'

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
    >
      <div
        className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm ${
          isUser ? 'bg-indigo-500 text-white' : 'glass text-gray-100'
        }`}
      >
        {message.content ? (
          <div className="space-y-2 leading-relaxed [&_a]:text-indigo-300 [&_a]:underline [&_code]:rounded [&_code]:bg-white/10 [&_code]:px-1">
            <ReactMarkdown>{message.content}</ReactMarkdown>
          </div>
        ) : (
          message.streaming && <span className="animate-pulse text-gray-400">Thinking…</span>
        )}
        {!isUser && message.steps && <AgentTrace steps={message.steps} />}
      </div>
    </motion.div>
  )
}
