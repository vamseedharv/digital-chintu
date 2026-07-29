import { useCallback, useEffect, useState } from 'react'
import { ApiError } from './client'
import { deleteFile, fetchFileManagerStatus, fetchFiles, uploadFile } from './files'
import type { FileEntry, FileStatusResponse } from './files'

export type FileManagerStatusState =
  { kind: 'loading' } | { kind: 'success'; data: FileStatusResponse } | { kind: 'error' }

export type FileListState =
  | { kind: 'loading' }
  | { kind: 'success'; data: FileEntry[] }
  | { kind: 'unavailable' }
  | { kind: 'error' }

export interface UseFileManagerResult {
  status: FileManagerStatusState
  directory: string
  listState: FileListState
  uploading: boolean
  uploadError: boolean
  navigateTo: (directory: string) => void
  upload: (file: File) => Promise<void>
  remove: (path: string) => Promise<void>
}

// Mirrors api/useSearch.ts's split status/query state shape: a one-shot
// GET /api/v1/files/status (is a sandbox root even configured) plus a
// separately-tracked directory listing that changes as the user browses
// and mutates — no polling, since nothing but this same client's own
// upload/delete calls ever changes what's in the sandbox.
export function useFileManager(): UseFileManagerResult {
  const [status, setStatus] = useState<FileManagerStatusState>({ kind: 'loading' })
  const [directory, setDirectory] = useState('')
  const [listState, setListState] = useState<FileListState>({ kind: 'loading' })
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState(false)

  useEffect(() => {
    let cancelled = false

    fetchFileManagerStatus()
      .then((data) => {
        if (!cancelled) setStatus({ kind: 'success', data })
      })
      .catch(() => {
        if (!cancelled) setStatus({ kind: 'error' })
      })

    return () => {
      cancelled = true
    }
  }, [])

  const load = useCallback(async (dir: string) => {
    setListState({ kind: 'loading' })
    try {
      const data = await fetchFiles(dir)
      setListState({ kind: 'success', data: data.entries })
    } catch (err) {
      // The backend returns 503 when no sandbox root is configured (see
      // backend/app/api/v1/endpoints/files.py) — surfaced as its own
      // state so the UI can show the same friendly message the upfront
      // status check would, rather than a generic load error.
      if (err instanceof ApiError && err.status === 503) {
        setListState({ kind: 'unavailable' })
      } else {
        setListState({ kind: 'error' })
      }
    }
  }, [])

  useEffect(() => {
    void load(directory)
  }, [load, directory])

  const navigateTo = useCallback((next: string) => setDirectory(next), [])

  const upload = useCallback(
    async (file: File) => {
      setUploading(true)
      setUploadError(false)
      try {
        await uploadFile(directory, file)
        await load(directory)
      } catch {
        setUploadError(true)
      } finally {
        setUploading(false)
      }
    },
    [directory, load],
  )

  const remove = useCallback(
    async (path: string) => {
      await deleteFile(path)
      await load(directory)
    },
    [directory, load],
  )

  return { status, directory, listState, uploading, uploadError, navigateTo, upload, remove }
}
