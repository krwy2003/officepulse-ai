// adres naszego backendu (przekierowywany przez proxy w Vite lub Nginx)
export const API_BASE = '/api'

// pomocnicza funkcja doklejajaca token logowania do naglowkow zapytania HTTP
export function buildAuthHeaders(
  token: string | null,
  extra: Record<string, string> = {},
): Record<string, string> {
  const naglowki: Record<string, string> = {}

  if (token) {
    naglowki['Authorization'] = 'Bearer ' + token
  }

  for (const klucz in extra) {
    naglowki[klucz] = extra[klucz]
  }

  return naglowki
}
