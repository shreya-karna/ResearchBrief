export const getToken = () => localStorage.getItem('rb_token') || ''
export const setToken = t => (t ? localStorage.setItem('rb_token', t) : localStorage.removeItem('rb_token'))

export async function api(path, opts = {}) {
  const t = getToken()
  const r = await fetch('/api' + path, { ...opts, headers: { ...(opts.headers || {}), ...(t ? { Authorization: 'Bearer ' + t } : {}) } })
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Something went wrong.')
  return body
}
