export const TOKEN_KEY = 'frame-admin-token'

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
}

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(options.headers as Record<string, string> || {}) }
  const token = getToken()
  if (token) headers['Authorization'] = `Bearer ${token}`
  if (options.body && !(options.body instanceof FormData)) headers['Content-Type'] = 'application/json'
  const resp = await fetch(path, { ...options, headers })
  if (resp.status === 401) {
    clearToken()
    if (window.location.hash !== '#/login') window.location.hash = '#/login'
    throw new Error('登录已过期')
  }
  const text = await resp.text()
  let data: any
  try { data = text ? JSON.parse(text) : {} } catch { data = { detail: text } }
  if (!resp.ok) throw new Error(data.detail || `请求失败 ${resp.status}`)
  return data as T
}

export function post<T = any>(path: string, body?: any) {
  return api<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })
}

export function del<T = any>(path: string) {
  return api<T>(path, { method: 'DELETE' })
}
