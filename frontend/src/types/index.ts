export type Tab = 'chat' | 'documents' | 'tickets' | 'users' | 'logs'
export type Theme = 'dark' | 'light'

export interface UserInfo {
  id: string
  username: string
  email: string
  full_name: string
  role: 'employee' | 'admin'
  department: string
  created_at?: string
}

export interface SourceChunk {
  chunk_id: string
  document_id: string
  document_title: string
  source_path: string
  author: string
  similarity: number
  content: string
}

export interface SupportSuggestion {
  recommended_team: string
  reason: string
  can_create_ticket: boolean
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: SourceChunk[]
  missing_knowledge?: boolean
  support_suggestion?: SupportSuggestion | null
  originalQuery?: string
}

export interface DocumentInfo {
  id: string
  title: string
  filename: string
  author: string
  source_path: string
  content_type: string
  status: string
  chunk_count: number
  created_at: string
  updated_at: string
}

export interface DocumentDetail extends DocumentInfo {
  raw_content: string
  chunks: { id: string; chunk_index: number; content: string }[]
}

export interface TicketInfo {
  id: string
  session_id: string | null
  title: string
  description: string
  target_team: string
  priority: 'low' | 'medium' | 'high'
  status: 'open' | 'in_progress' | 'resolved'
  created_by: string
  created_at: string
}

export interface QueryLogInfo {
  id: string
  session_id: string
  query: string
  matched_chunks: number
  top_similarity: number | null
  used_fallback: boolean
  latency_ms: number
  created_at: string
}

export const TEAMS = [
  'IT Helpdesk / SysAdmin',
  'Zespół DevOps / Platform',
  'Dział HR / People Ops',
  'Security / Bezpieczeństwo',
]
