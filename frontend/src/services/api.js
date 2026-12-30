const API_ROOT = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api'

export async function api(path, { token, ...options } = {}) {
  const headers = new Headers(options.headers || {})
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(`${API_ROOT}${path}`, { ...options, headers })
  const payload = response.status === 204 ? null : await response.json().catch(() => null)
  if (!response.ok) throw new Error(payload?.detail || 'Une erreur est survenue. Réessaie dans un instant.')
  return payload
}

export const titleCase = (value = '') =>
  value.replaceAll('_', ' ').replace(/\b\p{L}/gu, (letter) => letter.toLocaleUpperCase('fr-FR'))

export function displayCategory(value = '') {
  const normalized = value.toLowerCase().replaceAll('_', '').replaceAll(' ', '')
  if (normalized === 'foodanddrink') return 'Food & Drink'
  return titleCase(value)
}
