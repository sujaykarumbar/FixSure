let token = ''
let waiting: Promise<void> | undefined
export function setToken(value: string) {
  token = value
}
// Keep account selection tab-local. The refresh secret stays in an HttpOnly cookie.
const scopeKey = 'fixsure-session'
export function selectSession(scope?: string) {
  if (scope) sessionStorage.setItem(scopeKey, scope)
  else sessionStorage.removeItem(scopeKey)
  sessionStorage.removeItem('draft')
}
function sessionHeader(): Record<string, string> {
  const scope = sessionStorage.getItem(scopeKey)
  return scope ? { 'X-FixSure-Session': scope } : {}
}
async function refresh() {
  if (!waiting)
    waiting = (async () => {
      const res = await fetch('/api/auth/refresh', { method: 'POST', headers: sessionHeader() })
      if (res.status === 401) throw new Error('Sign in to continue')
      if (!res.ok) throw new Error('Could not reach the service. Please retry in a moment.')
      token = (await res.json()).access_token
    })().finally(() => {
      waiting = undefined
    })
  return waiting
}
export async function api<T = unknown>(
  path: string,
  method = 'GET',
  payload?: unknown,
  auth = true,
  blob = false,
  signal?: AbortSignal,
): Promise<T> {
  const run = () =>
    fetch('/api' + path, {
      method,
      cache: 'no-store',
      signal,
      headers: {
        ...(payload && !(payload instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
        ...(['/auth/register', '/auth/login', '/auth/first-admin'].includes(path)
          ? { 'X-FixSure-Session': 'new' }
          : path === '/auth/logout'
            ? sessionHeader()
            : {}),
        ...(auth && token ? { Authorization: 'Bearer ' + token } : {}),
      },
      body: payload instanceof FormData ? payload : JSON.stringify(payload),
    })
  let result: Response
  try {
    if (auth && !token) await refresh()
    result = await run()
    if (!signal?.aborted && auth && result.status === 401) {
      await refresh()
      result = await run()
    }
  } catch (e) {
    if (!signal?.aborted && auth && e instanceof Error && e.message === 'Sign in to continue')
      window.location.replace('/login?next=' + encodeURIComponent(location.pathname + location.search))
    throw e
  }
  if (!result.ok)
    throw new Error((await result.json().catch(() => null))?.detail || 'Service unavailable. Try again.')
  return (blob ? result.blob() : result.json()) as Promise<T>
}
export async function upload(file: File, purpose: string) {
  const form = new FormData()
  form.set('file', file)
  return api<{ id: string; mime: string }>('/files/' + purpose, 'POST', form)
}
export async function download(path: string, name: string) {
  const blob = await api<Blob>(path, 'GET', undefined, true, true)
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download =
    name + (name.startsWith('identity-') ? (blob.type === 'application/pdf' ? '.pdf' : '.jpg') : '')
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 20000)
}
