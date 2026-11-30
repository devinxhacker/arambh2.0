import { create } from 'zustand'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
  confidence?: number
  language?: string
  usedWebSearch?: boolean
  webSearchStatus?: string
  timestamp: Date
  isStreaming?: boolean
}

export interface Source {
  college_name?: string
  source_url?: string
  doc_type?: string
  relevance?: number
}

export interface Session {
  session_id: string
  title?: string
  updated_at: string
  messages?: Message[]
}

interface ChatState {
  messages: Message[]
  sessions: Session[]
  currentSessionId: string | null
  isLoading: boolean
  collegeFilter: string | null
  language: string
  enableRag: boolean           // NEW: RAG tool toggle
  enableWebSearch: boolean     // NEW: Web search tool toggle
  addMessage: (msg: Message) => void
  updateLastMessage: (
    content: string,
    done?: boolean,
    sources?: Source[],
    metadata?: Pick<Message, 'language' | 'usedWebSearch' | 'webSearchStatus'>,
  ) => void
  setLoading: (v: boolean) => void
  setSession: (id: string) => void
  clearMessages: () => void
  setSessions: (sessions: Session[]) => void
  setCollegeFilter: (id: string | null) => void
  setLanguage: (lang: string) => void
  setEnableRag: (enabled: boolean) => void             // NEW
  setEnableWebSearch: (enabled: boolean) => void       // NEW
}

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  sessions: [],
  currentSessionId: null,
  isLoading: false,
  collegeFilter: null,
  language: 'auto',
  enableRag: true,                                     // NEW: Default enabled
  enableWebSearch: true,                               // NEW: Default enabled
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  updateLastMessage: (content, done = false, sources, metadata) =>
    set((s) => {
      const msgs = [...s.messages]
      const last = msgs[msgs.length - 1]
      if (last && last.role === 'assistant') {
        msgs[msgs.length - 1] = {
          ...last, ...metadata, content: last.content + content,
          isStreaming: !done,
          sources: sources || last.sources,
        }
      }
      return { messages: msgs }
    }),
  setLoading: (v) => set({ isLoading: v }),
  setSession: (id) => set({ currentSessionId: id, messages: [] }),
  clearMessages: () => set({ messages: [] }),
  setSessions: (sessions) => set({ sessions }),
  setCollegeFilter: (id) => set({ collegeFilter: id }),
  setLanguage: (lang) => set({ language: lang }),
  setEnableRag: (enabled) => set({ enableRag: enabled }),              // NEW
  setEnableWebSearch: (enabled) => set({ enableWebSearch: enabled }),  // NEW
}))
