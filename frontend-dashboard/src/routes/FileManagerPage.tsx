import { useRef } from 'react'
import type { ChangeEvent } from 'react'
import { Download, File as FileIcon, Folder, FolderOpen, Trash2, Upload, X } from 'lucide-react'
import { Link } from 'react-router'
import { fileContentUrl } from '../api/files'
import { useFileManager } from '../api/useFileManager'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { Text } from '../components/ui/Text'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { useTranslation } from '../i18n/useTranslation'

const CLOSE_BUTTON_CLASSES =
  'absolute right-5 top-5 z-20 flex h-10 w-10 items-center justify-center rounded-full backdrop-blur-md transition-colors hover:bg-white/10'
const CLOSE_BUTTON_STYLE = {
  border: '1px solid oklch(0.5 0.14 var(--aria-h1) / 0.5)',
  background: 'oklch(0.15 0.02 265 / 0.5)',
  color: 'var(--aria-text0)',
}

function formatBytes(bytes: number | null): string {
  if (bytes === null) return ''
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB']
  let value = bytes / 1024
  let unitIndex = 0
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex += 1
  }
  return `${value.toFixed(1)} ${units[unitIndex]}`
}

// The File Manager fullscreen screen — launched from the dashboard's
// Files tile (components/dashboard/FilesWidget.tsx). Every path/filename
// this screen ever sends the backend is caller-supplied only in the
// sense of "which existing entry the user clicked" or "what they typed
// into the native file picker" — the actual containment guarantee lives
// entirely server-side (app/core/files/local_directory_provider.py's
// `_safe_join`), so this screen never tries to second-guess or
// pre-validate a path itself; it just reflects whatever the backend
// reports (a 404 for an unlisted directory, a 409 for a name collision,
// etc.) via useFileManager's state.
export function FileManagerPage() {
  const { t } = useTranslation()
  const { status, directory, listState, uploading, uploadError, navigateTo, upload, remove } =
    useFileManager()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const unavailable = status.kind === 'success' && !status.data.available
  const breadcrumbSegments = directory ? directory.split('/') : []

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (file) void upload(file)
  }

  if (unavailable) {
    return (
      <VoiceSurface className="items-center justify-center p-6">
        <Link
          to="/"
          aria-label={t('files.backToDashboard')}
          className={CLOSE_BUTTON_CLASSES}
          style={CLOSE_BUTTON_STYLE}
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </Link>
        <div className="relative z-10">
          <EmptyState
            icon={FolderOpen}
            title={t('files.unavailableTitle')}
            description={t('files.unavailableDescription')}
          />
        </div>
      </VoiceSurface>
    )
  }

  return (
    <VoiceSurface className="items-center">
      <h1 className="sr-only">{t('files.title')}</h1>
      <Link
        to="/"
        aria-label={t('files.backToDashboard')}
        className={CLOSE_BUTTON_CLASSES}
        style={CLOSE_BUTTON_STYLE}
      >
        <X className="h-5 w-5" aria-hidden="true" />
      </Link>

      <div className="relative z-10 flex h-full w-full max-w-3xl flex-col overflow-y-auto px-6 py-16">
        <nav
          aria-label={t('files.breadcrumbLabel')}
          className="mb-4 flex flex-wrap items-center gap-1 text-sm"
        >
          <button
            type="button"
            onClick={() => navigateTo('')}
            className="font-medium text-brand-400 hover:underline"
          >
            {t('files.root')}
          </button>
          {breadcrumbSegments.map((segment, index) => {
            const segmentPath = breadcrumbSegments.slice(0, index + 1).join('/')
            return (
              <span key={segmentPath} className="flex items-center gap-1">
                <span aria-hidden="true" style={{ color: 'var(--aria-muted0)' }}>
                  /
                </span>
                <button
                  type="button"
                  onClick={() => navigateTo(segmentPath)}
                  className="font-medium text-brand-400 hover:underline"
                >
                  {segment}
                </button>
              </span>
            )
          })}
        </nav>

        <div className="mb-4 flex items-center justify-between gap-3">
          <Text variant="muted">{t('files.uploadHint')}</Text>
          <div>
            <input
              ref={fileInputRef}
              type="file"
              onChange={handleFileChange}
              className="sr-only"
              aria-label={t('files.upload')}
            />
            <Button type="button" loading={uploading} onClick={() => fileInputRef.current?.click()}>
              <Upload className="mr-1.5 h-4 w-4" aria-hidden="true" />
              {t('files.upload')}
            </Button>
          </div>
        </div>

        {uploadError && (
          <Text role="alert" className="mb-3 text-red-500 dark:text-red-400">
            {t('files.uploadError')}
          </Text>
        )}

        {listState.kind === 'loading' && (
          <span className="sr-only" role="status">
            {t('files.loadingSrOnly')}
          </span>
        )}

        {listState.kind === 'error' && (
          <Text variant="muted" role="alert">
            {t('files.loadError')}
          </Text>
        )}

        {listState.kind === 'unavailable' && (
          <Text variant="muted" role="alert">
            {t('files.unavailableDescription')}
          </Text>
        )}

        {listState.kind === 'success' && listState.data.length === 0 && (
          <Text variant="muted">{t('files.empty')}</Text>
        )}

        {listState.kind === 'success' && listState.data.length > 0 && (
          <ul className="divide-y" style={{ borderColor: 'oklch(0.5 0.08 var(--aria-h1) / 0.2)' }}>
            {listState.data.map((entry) => (
              <li
                key={entry.path}
                className="flex items-center gap-3 py-2.5"
                style={{ borderColor: 'oklch(0.5 0.08 var(--aria-h1) / 0.2)' }}
              >
                {entry.is_directory ? (
                  <button
                    type="button"
                    onClick={() => navigateTo(entry.path)}
                    className="flex min-w-0 flex-1 items-center gap-2 text-left"
                  >
                    <Folder
                      className="h-4 w-4 shrink-0"
                      aria-hidden="true"
                      style={{ color: 'var(--aria-muted0)' }}
                    />
                    <Text className="truncate">{entry.name}</Text>
                  </button>
                ) : (
                  <div className="flex min-w-0 flex-1 items-center gap-2">
                    <FileIcon
                      className="h-4 w-4 shrink-0"
                      aria-hidden="true"
                      style={{ color: 'var(--aria-muted0)' }}
                    />
                    <Text className="truncate">{entry.name}</Text>
                    {entry.size_bytes !== null && (
                      <Text variant="caption" className="shrink-0">
                        {formatBytes(entry.size_bytes)}
                      </Text>
                    )}
                  </div>
                )}
                {!entry.is_directory && (
                  <>
                    <a
                      href={fileContentUrl(entry.path)}
                      download={entry.name}
                      aria-label={t('files.download', { name: entry.name })}
                      className="shrink-0 text-slate-400 hover:text-brand-400"
                    >
                      <Download className="h-4 w-4" aria-hidden="true" />
                    </a>
                    <button
                      type="button"
                      onClick={() => void remove(entry.path)}
                      aria-label={t('files.delete', { name: entry.name })}
                      className="shrink-0 text-slate-400 hover:text-red-500"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </VoiceSurface>
  )
}
