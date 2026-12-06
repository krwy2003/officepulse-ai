export const API_BASE = '/api'

export function buildAuthHeaders(
  token: string | null,
  extra: Record<string, string> = {},
): Record<string, string> {
  return token ? { Authorization: `Bearer ${token}`, ...extra } : extra
}
