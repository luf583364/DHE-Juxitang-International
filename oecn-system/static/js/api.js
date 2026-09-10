export class ApiError extends Error {
  constructor(code, status) { super(code); this.code = code; this.status = status; }
}
let csrf = '';
export async function api(path, {method = 'GET', body} = {}) {
  const multipart = body instanceof FormData;
  const response = await fetch('/app/api/' + path, {
    method, credentials: 'same-origin', cache: 'no-store',
    headers: method === 'GET' ? {} : {'X-CSRFToken': csrf, ...(!multipart ? {'Content-Type': 'application/json'} : {})},
    body: method === 'GET' ? undefined : multipart ? body : JSON.stringify(body ?? {}),
  });
  const result = await response.json().catch(() => ({error: response.status === 403 ? 'forbidden' : 'network'}));
  if (!response.ok) throw new ApiError(result.error || 'network', response.status);
  if (result.csrf_token) csrf = result.csrf_token;
  return result;
}
