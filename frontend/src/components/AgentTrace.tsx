import { useState } from 'react'
import type { AgentStep } from '../types'

export function AgentTrace({ steps }: { steps: AgentStep[] }) {
  const [open, setOpen] = useState(false)
  if (steps.length === 0) return null

  return (
    <div className="mt-2 text-xs">
      <button
        onClick={() => setOpen((o) => !o)}
        className="font-medium text-indigo-300/80 hover:text-indigo-300"
      >
        {open ? '▾' : '▸'} Agent trace ({steps.length} tool call{steps.length !== 1 ? 's' : ''})
      </button>
      {open && (
        <div className="mt-2 space-y-2">
          {steps.map((step, i) => (
            <div key={i} className="rounded-lg border-l-2 border-indigo-400/50 bg-indigo-400/5 p-3">
              <div className="font-mono text-indigo-300">
                → {step.tool}({JSON.stringify(step.arguments)})
              </div>
              <div className="mt-1 max-h-40 overflow-y-auto font-mono whitespace-pre-wrap text-gray-400">
                {step.observation}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
