import { Globe } from 'lucide-react'

interface WebSearchToggleProps {
  enabled: boolean
  onToggle: (enabled: boolean) => void
}

export function WebSearchToggle({ enabled, onToggle }: WebSearchToggleProps) {
  return (
    <button
      type="button"
      onClick={() => onToggle(!enabled)}
      aria-label={enabled ? 'Disable web search' : 'Enable web search'}
      aria-pressed={enabled}
      className={`w-9 h-9 rounded-lg flex items-center justify-center transition-all ${
        enabled
          ? 'bg-green-100 text-green-600 hover:bg-green-200'
          : 'bg-slate-100 text-slate-400 hover:bg-slate-200'
      }`}
      title={enabled
        ? 'Web search enabled — used for current facts, explicit web requests, or missing local evidence'
        : 'Web search disabled'}
    >
      <Globe className="w-4 h-4" />
    </button>
  )
}
