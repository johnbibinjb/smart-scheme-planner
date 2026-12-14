const TOKEN_KEY = 'schemewise.access_token'

function safeStorage(): Storage | null {
  try {
    return window.sessionStorage
  } catch {
    return null
  }
}

let accessToken: string | null = safeStorage()?.getItem(TOKEN_KEY) ?? null
const listeners = new Set<(token: string | null) => void>()

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string | null): void {
  accessToken = token
  const storage = safeStorage()
  if (storage) {
    if (token) storage.setItem(TOKEN_KEY, token)
    else storage.removeItem(TOKEN_KEY)
  }
  listeners.forEach((listener) => listener(token))
}

export function onTokenChange(listener: (token: string | null) => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function clearSessionToken(): void {
  setAccessToken(null)
}
