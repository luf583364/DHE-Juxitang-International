export class ApiError extends Error {
  constructor(code, status) { super(code); this.code = code; this.status = status; }
}
let csrf = '';
let sessionUserId = null;
export async function api(path, {method = 'GET', body} = {}) {
  const multipart = body instanceof FormData;
  const send = () => fetch('/app/api/' + path, {
    method, credentials: 'same-origin', cache: 'no-store',
    headers: method === 'GET' ? {} : {'X-CSRFToken': csrf, ...(!multipart ? {'Content-Type': 'application/json'} : {})},
    body: method === 'GET' ? undefined : multipart ? body : JSON.stringify(body ?? {}),
  });
  let response = await send();
  // Django rejects a stale CSRF token before the API view and returns HTML, not a JSON permission error.
  if (method !== 'GET' && sessionUserId !== null && response.status === 403 &&
      !response.headers.get('content-type')?.includes('application/json')) {
    const current = await fetch('/app/api/session/', {credentials: 'same-origin', cache: 'no-store'});
    if (!current.ok) throw new ApiError('network', current.status);
    const session = await current.json();
    if (session.user?.id !== sessionUserId) throw new ApiError('session_changed', 403);
    if (!session.csrf_token) throw new ApiError('csrf_failed', 403);
    csrf = session.csrf_token;
    response = await send();
  }
  const result = await response.json().catch(() => ({error: response.status === 403 ? 'csrf_failed' : 'network'}));
  if (!response.ok) throw new ApiError(result.error || 'network', response.status);
  if (result.csrf_token) csrf = result.csrf_token;
  if (path === 'session/') sessionUserId = result.user?.id ?? null;
  if (method !== 'GET' && path !== 'logout/') {
    try { localStorage.setItem('oecn-workspace-change', String(Date.now())); } catch (_) { /* Other tabs will catch the next poll. */ }
  }
  return result;
}
