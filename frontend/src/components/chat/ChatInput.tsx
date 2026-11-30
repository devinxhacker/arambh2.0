import { useRef, useEffect, useState, KeyboardEvent } from 'react'
import { Send, Mic, MicOff } from 'lucide-react'
import { WebSearchToggle } from './WebSearchToggle'

interface SpeechRecognitionResultLike {
  0?: { transcript: string }
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>
}

interface SpeechRecognitionLike {
  lang: string
  continuous: boolean
  interimResults: boolean
  onresult: ((event: SpeechRecognitionEventLike) => void) | null
  onerror: (() => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike
type SpeechWindow = Window & {
  SpeechRecognition?: SpeechRecognitionConstructor
  webkitSpeechRecognition?: SpeechRecognitionConstructor
}

interface Props {
  value: string
  onChange: (v: string) => void
  onSend: () => void
  disabled?: boolean
  language: string
  onLanguageChange: (l: string) => void
  enableWebSearch?: boolean
  onWebSearchToggle?: (enabled: boolean) => void
}

export function ChatInput({ 
  value, onChange, onSend, disabled, language, onLanguageChange,
  enableWebSearch = true, onWebSearchToggle
}: Props) {
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)
  const [isListening, setIsListening] = useState(false)
  const [speechError, setSpeechError] = useState('')
  const speechWindow = typeof window === 'undefined' ? undefined : window as SpeechWindow
  const Recognition = speechWindow?.SpeechRecognition || speechWindow?.webkitSpeechRecognition

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 128)}px`
  }, [value])

  const handleKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (value.trim() && !disabled) onSend()
    }
  }

  const handleVoiceInput = () => {
    if (recognitionRef.current) {
      recognitionRef.current.stop()
      return
    }

    if (!Recognition) {
      setSpeechError('Voice input is not supported in this browser.')
      return
    }

    const recognition = new Recognition()
    const browserLanguage = typeof navigator === 'undefined' ? '' : navigator.language.toLowerCase()
    recognition.lang = language === 'hi' || (language === 'auto' && browserLanguage.startsWith('hi'))
      ? 'hi-IN'
      : language === 'mr' || (language === 'auto' && browserLanguage.startsWith('mr'))
        ? 'mr-IN'
        : 'en-IN'
    recognition.continuous = false
    recognition.interimResults = false
    recognition.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((result) => result[0]?.transcript || '')
        .join(' ')
        .trim()
      if (transcript) onChange([value.trim(), transcript].filter(Boolean).join(' '))
    }
    recognition.onerror = () => {
      setSpeechError('Voice input failed. Check microphone access and try again.')
    }
    recognition.onend = () => {
      recognitionRef.current = null
      setIsListening(false)
    }

    setSpeechError('')
    recognitionRef.current = recognition
    setIsListening(true)
    try {
      recognition.start()
    } catch {
      recognitionRef.current = null
      setIsListening(false)
      setSpeechError('Could not start voice input. Please try again.')
    }
  }

  useEffect(() => () => recognitionRef.current?.stop(), [])

  const placeholders: Record<string, string> = {
    en: 'Ask about fees, placements, cutoffs... (Enter to send)',
    hi: 'फीस, प्लेसमेंट, कटऑफ के बारे में पूछें...',
    mr: 'फी, प्लेसमेंट, कटऑफबद्दल विचारा...',
  }

  return (
    <div className="bg-white border-t border-slate-200 px-4 py-3">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-end gap-2 bg-slate-50 border border-slate-200 rounded-2xl px-3 py-2 focus-within:border-primary-400 focus-within:ring-2 focus-within:ring-primary-100 transition-all">
          <textarea
            ref={textareaRef}
            value={value}
            onChange={e => onChange(e.target.value)}
            onKeyDown={handleKey}
            placeholder={placeholders[language] || placeholders.en}
            rows={1}
            disabled={disabled}
            className="flex-1 resize-none bg-transparent text-sm text-slate-800 placeholder-slate-400 focus:outline-none py-1 min-h-[36px] max-h-32"
          />
          <div className="flex items-center gap-1 shrink-0 pb-0.5">
            <button
              type="button"
              onClick={handleVoiceInput}
              disabled={disabled || (!Recognition && !isListening)}
              aria-label={isListening ? 'Stop voice input' : 'Start voice input'}
              aria-pressed={isListening}
              title={isListening ? 'Stop voice input' : `Dictate in ${language.toUpperCase()}`}
              className={`w-8 h-8 rounded-xl flex items-center justify-center transition-colors ${
                isListening
                  ? 'bg-red-100 text-red-600'
                  : 'text-slate-500 hover:bg-slate-200 disabled:text-slate-300'
              }`}
            >
              {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>
            {onWebSearchToggle && (
              <WebSearchToggle 
                enabled={enableWebSearch} 
                onToggle={onWebSearchToggle}
              />
            )}
            <select
              value={language}
              onChange={e => onLanguageChange(e.target.value)}
              aria-label="Response language"
              title="Choose the reply language, or let Arambh detect it"
              className="text-xs text-slate-500 bg-transparent border-none focus:outline-none cursor-pointer"
            >
              <option value="auto">AUTO</option>
              <option value="en">EN</option>
              <option value="hi">HI</option>
              <option value="mr">MR</option>
            </select>
            <button
              type="button"
              onClick={() => onSend()}
              disabled={!value.trim() || disabled}
              aria-label="Send message"
              title="Send message"
              className="w-8 h-8 bg-primary-600 hover:bg-primary-700 disabled:bg-slate-300 text-white rounded-xl flex items-center justify-center transition-colors"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
        <p className="text-xs text-center text-slate-400 mt-1.5">
          Answers grounded in official data. Verify important decisions with the college directly.
        </p>
        {(speechError || !Recognition) && (
          <p role="status" className="text-xs text-center text-amber-700 mt-1">
            {speechError || 'Voice input is not supported in this browser.'}
          </p>
        )}
      </div>
    </div>
  )
}
