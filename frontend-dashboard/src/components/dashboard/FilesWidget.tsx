import { FolderOpen } from 'lucide-react'
import { Link } from 'react-router'
import { useFileManager } from '../../api/useFileManager'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const PREVIEW_COUNT = 5

// 035_File_Manager's dashboard entry point — a read-only preview of the
// sandbox root (name-only, no upload/delete controls) with an expand
// link into the full browser, mirroring NowPlayingTile's own
// summary-tile-plus-full-page split (routes/FileManagerPage.tsx).
export function FilesWidget() {
  const { t } = useTranslation()
  const { status, listState } = useFileManager()

  const unavailable = status.kind === 'success' && !status.data.available

  return (
    <WidgetCard icon={FolderOpen} title={t('dashboard.files.title')}>
      {unavailable && (
        <Text variant="muted" role="alert">
          {t('dashboard.files.unavailable')}
        </Text>
      )}

      {!unavailable && listState.kind === 'loading' && (
        <span className="sr-only" role="status">
          {t('dashboard.files.loadingSrOnly')}
        </span>
      )}

      {!unavailable && listState.kind === 'error' && (
        <Text variant="muted">{t('dashboard.files.loadError')}</Text>
      )}

      {!unavailable && listState.kind === 'unavailable' && (
        <Text variant="muted" role="alert">
          {t('dashboard.files.unavailable')}
        </Text>
      )}

      {!unavailable && listState.kind === 'success' && listState.data.length === 0 && (
        <Text variant="muted">{t('dashboard.files.empty')}</Text>
      )}

      {!unavailable && listState.kind === 'success' && listState.data.length > 0 && (
        <ul className="space-y-1.5">
          {listState.data.slice(0, PREVIEW_COUNT).map((entry) => (
            <li key={entry.path}>
              <Text className="truncate">{entry.name}</Text>
            </li>
          ))}
        </ul>
      )}

      <Link
        to="/files"
        className="mt-3 inline-block text-xs font-medium uppercase tracking-wide text-brand-600 hover:underline dark:text-brand-400"
      >
        {t('dashboard.files.open')}
      </Link>
    </WidgetCard>
  )
}
