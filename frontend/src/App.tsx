import { ChatPanel } from './components/ChatPanel'
import { DocumentSidebar } from './components/DocumentSidebar'
import { Hero3D } from './components/Hero3D'

function App() {
  return (
    <div className="mx-auto flex h-screen max-w-6xl flex-col p-6">
      <header className="mb-4">
        <div className="mb-1 flex items-center gap-2">
          <span className="rounded-full border border-indigo-400/40 bg-indigo-400/10 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-indigo-300 uppercase">
            MCP
          </span>
          <span className="rounded-full border border-indigo-400/40 bg-indigo-400/10 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-indigo-300 uppercase">
            NVIDIA Nemotron
          </span>
        </div>
        <h1 className="text-2xl font-bold text-gray-100">Document Copilot</h1>
        <p className="text-sm text-gray-500">Chat with your documents through a real MCP tool-calling agent.</p>
      </header>

      <div className="mb-4">
        <Hero3D />
      </div>

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 md:grid-cols-[280px_1fr]">
        <DocumentSidebar />
        <ChatPanel />
      </div>
    </div>
  )
}

export default App
