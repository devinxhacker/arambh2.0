import { useState } from 'react'
import { Database, Globe } from 'lucide-react'

interface ToolSelectorProps {
  enableRag: boolean
  enableWebSearch: boolean
  onToggleRag: (enabled: boolean) => void
  onToggleWebSearch: (enabled: boolean) => void
}

export function ToolSelector({
  enableRag,
  enableWebSearch,
  onToggleRag,
  onToggleWebSearch,
}: ToolSelectorProps) {
  
  const handleToggleRag = () => {
    // Can't disable both — if web search is on, can disable RAG
    if (!enableRag || enableWebSearch) {
      onToggleRag(!enableRag)
    }
  }
  
  const handleToggleWebSearch = () => {
    // Can't disable both — if RAG is on, can disable web search
    if (!enableWebSearch || enableRag) {
      onToggleWebSearch(!enableWebSearch)
    }
  }

  return (
    <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-2">
      <p className="text-xs font-semibold text-slate-600 uppercase">Search Tools</p>
      
      <div className="flex gap-2">
        {/* RAG Toggle */}
        <button
          onClick={handleToggleRag}
          disabled={enableRag && !enableWebSearch}  // Can't disable if web search is off
          className={`flex-1 flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-all ${
            enableRag
              ? 'bg-blue-100 text-blue-700 border border-blue-300'
              : 'bg-white text-slate-500 border border-slate-200'
          } ${enableRag && !enableWebSearch ? 'opacity-50 cursor-not-allowed' : 'hover:border-blue-300'}`}
          title={enableRag && !enableWebSearch ? "Can't disable — at least one tool must be enabled" : ""}
        >
          <Database className="w-4 h-4" />
          <span>College Database</span>
          {enableRag && <span className="ml-auto text-xs">✓</span>}
        </button>
        
        {/* Web Search Toggle */}
        <button
          onClick={handleToggleWebSearch}
          disabled={enableWebSearch && !enableRag}  // Can't disable if RAG is off
          className={`flex-1 flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-all ${
            enableWebSearch
              ? 'bg-green-100 text-green-700 border border-green-300'
              : 'bg-white text-slate-500 border border-slate-200'
          } ${enableWebSearch && !enableRag ? 'opacity-50 cursor-not-allowed' : 'hover:border-green-300'}`}
          title={enableWebSearch && !enableRag ? "Can't disable — at least one tool must be enabled" : ""}
        >
          <Globe className="w-4 h-4" />
          <span>Web Search</span>
          {enableWebSearch && <span className="ml-auto text-xs">✓</span>}
        </button>
      </div>
      
      <p className="text-xs text-slate-500 italic">
        {enableRag && enableWebSearch
          ? "Using both tools for best results"
          : enableRag
          ? "Using college database only"
          : "Using web search only"}
      </p>
    </div>
  )
}
