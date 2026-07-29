import { API_BASE_URL, apiDelete, apiGet, apiPostFormData } from './client'

export interface FileStatusResponse {
  available: boolean
  max_upload_bytes: number
}

export interface FileEntry {
  path: string
  name: string
  is_directory: boolean
  size_bytes: number | null
  modified_at: string
}

export interface FileListResponse {
  path: string
  entries: FileEntry[]
}

export function fetchFileManagerStatus(): Promise<FileStatusResponse> {
  return apiGet<FileStatusResponse>('/api/v1/files/status')
}

export function fetchFiles(directory: string = ''): Promise<FileListResponse> {
  const query = directory ? `?path=${encodeURIComponent(directory)}` : ''
  return apiGet<FileListResponse>(`/api/v1/files${query}`)
}

export function uploadFile(directory: string, file: File): Promise<FileEntry> {
  const formData = new FormData()
  formData.append('path', directory)
  formData.append('file', file)
  return apiPostFormData<FileEntry>('/api/v1/files/upload', formData)
}

export function deleteFile(path: string): Promise<void> {
  return apiDelete(`/api/v1/files?path=${encodeURIComponent(path)}`)
}

// The file itself is served by the backend (a plain download link, not a
// fetch call this app's own ApiError/JSON handling applies to) — mirrors
// api/photos.ts's own photoImageUrl().
export function fileContentUrl(path: string): string {
  return `${API_BASE_URL}/api/v1/files/content?path=${encodeURIComponent(path)}`
}
