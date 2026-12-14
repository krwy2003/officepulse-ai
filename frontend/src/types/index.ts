// podstawowe typy zakladek i motywu kolorystycznego
export type Tab = 'chat' | 'team_chat' | 'documents' | 'tickets' | 'users' | 'logs'
export type Theme = 'dark' | 'light'

// dostepne role uzytkownikow w systemie
export type UserRole = 'employee' | 'hr' | 'admin'

// dane zalogowanego uzytkownika
export interface UserInfo {
  id: string
  username: string
  email: string
  full_name: string
  role: UserRole
  department: string
  created_at?: string
}

// fragment dokumentu zwracany jako zrodlo odpowiedzi w czacie
export interface SourceChunk {
  chunk_id: string
  document_id: string
  document_title: string
  source_path: string
  author: string
  category?: string
  similarity: number
  content: string
}

// podpowiedz kontaktu ze wsparciem gdy w bazie brakuje informacji
export interface SupportSuggestion {
  recommended_team: string
  reason: string
  can_create_ticket: boolean
}

// pojedyncza wiadomosc wyswietlana w oknie czatu AI
export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: SourceChunk[]
  missing_knowledge?: boolean
  support_suggestion?: SupportSuggestion | null
  originalQuery?: string
}

// dane dokumentu na liscie w bazie wiedzy
export interface DocumentInfo {
  id: string
  title: string
  filename: string
  author: string
  category: string
  source_path: string
  content_type: string
  status: string
  chunk_count: number
  created_at: string
  updated_at: string
}

// szczegolowe dane dokumentu razem z cala trescia i podzialem na chunki
export interface DocumentDetail extends DocumentInfo {
  raw_content: string
  chunks: { id: string; chunk_index: number; content: string }[]
}

// dane zgloszenia wsparcia (ticketu)
export interface TicketInfo {
  id: string
  session_id: string | null
  title: string
  description: string
  target_team: string
  priority: 'low' | 'medium' | 'high'
  status: 'open' | 'in_progress' | 'resolved'
  created_by: string
  comment_count: number
  created_at: string
}

// pojedynczy komentarz w watku pod zgloszeniem
export interface TicketCommentInfo {
  id: string
  ticket_id: string
  author_username: string
  author_name: string
  author_role: string
  content: string
  created_at: string
}

// podstawowe dane wspolpracownika w komunikatorze zespolowym
export interface ColleagueInfo {
  username: string
  full_name: string
  department: string
  role: string
}

// wiadomosc w komunikatorze miedzy pracownikami (ze statusem odczytania Sent / Seen)
export interface TeamMessageInfo {
  id: string
  channel: string
  sender_username: string
  sender_name: string
  recipient_username: string | null
  content: string
  is_read: boolean
  read_at: string | null
  seen_by: string[]
  created_at: string
}

// podsumowanie nieprzeczytanych wiadomosci do powiadomien
export interface UnreadSummary {
  total_unread: number
  direct_unread: Record<string, number>
  channel_unread: Record<string, number>
  latest_messages: TeamMessageInfo[]
}

// docelowa rozmowa po kliknieciu w powiadomienie o nowej wiadomosci
export type TeamChatTarget =
  | { mode: 'channel'; channel: string }
  | { mode: 'direct'; username: string }

// wpis w logach zapytan wyswietlany dla administratora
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

// lista dzialow wsparcia dostepna przy tworzeniu zgloszenia
export const TEAMS = [
  'IT Helpdesk / SysAdmin',
  'Zespół DevOps / Platform',
  'Dział HR / People Ops',
  'Security / Bezpieczeństwo',
]

// lista kategorii / dzialow dla dokumentow w bazie wiedzy
export const DOCUMENT_CATEGORIES = [
  'Ogólne',
  'IT / Helpdesk',
  'DevOps',
  'HR',
  'Onboarding',
  'Bezpieczeństwo',
]

// lista kanalow w komunikatorze miedzy pracownikami
export const TEAM_CHANNELS = [
  'ogólny',
  'IT / Helpdesk',
  'DevOps',
  'HR',
  'Onboarding',
]
