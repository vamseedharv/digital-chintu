export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

// Derives the WebSocket origin from API_BASE_URL (http -> ws, https -> wss)
// rather than a separate env var — there's only ever one backend origin.
export const API_WS_BASE_URL = API_BASE_URL.replace(/^http/, 'ws')

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`)

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }

  return (await response.json()) as T
}

export async function apiPatch<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }

  return (await response.json()) as T
}

export async function apiPut<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }

  return (await response.json()) as T
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }

  return (await response.json()) as T
}

// For endpoints that return 204 No Content (e.g. a hard delete) — no
// body to parse.
export async function apiDelete(path: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}${path}`, { method: 'DELETE' })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }
}

// For POST endpoints that return 204 No Content — a fire-and-forget
// command (e.g. Spotify's playback/play) rather than a resource create,
// so there's nothing to parse back, same reasoning as apiDelete above.
export async function apiPostNoContent(path: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}${path}`, { method: 'POST' })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }
}

// For POST endpoints that take a body but return 204 No Content (e.g.
// 041_Home_Assistant's service-call endpoint — a command with
// parameters, unlike apiPostNoContent's no-argument commands above).
export async function apiPostNoContentWithBody(path: string, body: unknown): Promise<void> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }
}

// For multipart/form-data uploads (035_File_Manager's file upload) —
// deliberately omits a Content-Type header, unlike the JSON-body helpers
// above, so the browser sets its own multipart boundary.
export async function apiPostFormData<T>(path: string, formData: FormData): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    body: formData,
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }

  return (await response.json()) as T
}

// For uploading a raw binary buffer (051_Browser_Wake_Word's captured PCM
// audio) — deliberately not JSON-encoded and not multipart (apiPostFormData
// is the wrong shape for a single small binary blob), sent as
// application/octet-stream with the exact bytes as the request body.
export async function apiPostBinary<T>(path: string, body: ArrayBuffer): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body,
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }

  return (await response.json()) as T
}

// For endpoints that return raw bytes (e.g. audio/wav) instead of JSON.
export async function apiPostForBlob(path: string, body: unknown): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }

  return await response.blob()
}
