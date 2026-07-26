import { useState } from 'react'
import type { FormEvent } from 'react'
import { Search as SearchIcon } from 'lucide-react'
import { useSearch } from '../../api/useSearch'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import type { IconBadgeAccent } from '../ui/IconBadge'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// 034_Search's dashboard entry point — a real, functioning widget (not a
// PlaceholderWidget) since search is actually implemented in this pass,
// unlike Weather/Reminders/To-do/Shopping list above it on the grid.
export function SearchWidget({ accent }: { accent?: IconBadgeAccent }) {
  const { t } = useTranslation()
  const { status, queryState, runSearch } = useSearch()
  const [query, setQuery] = useState('')

  // Known-unavailable *before* any search attempt — lets the widget hint
  // this upfront (and skip a pointless round trip) rather than making the
  // user submit a query just to discover the same thing a moment later.
  const knownUnavailable = status.kind === 'success' && !status.data.available

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = query.trim()
    if (trimmed) void runSearch(trimmed)
  }

  return (
    <WidgetCard icon={SearchIcon} title={t('dashboard.search.title')} accent={accent}>
      <form onSubmit={handleSubmit} className="flex gap-2">
        <label htmlFor="dashboard-search-input" className="sr-only">
          {t('dashboard.search.title')}
        </label>
        <input
          id="dashboard-search-input"
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t('dashboard.search.placeholder')}
          className="w-full min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50"
        />
        <Button
          type="submit"
          loading={queryState.kind === 'searching'}
          disabled={!query.trim() || knownUnavailable}
        >
          <span className="sr-only sm:not-sr-only">{t('dashboard.search.submit')}</span>
        </Button>
      </form>

      <div className="mt-3">
        {queryState.kind === 'searching' && (
          <span className="sr-only" role="status">
            {t('dashboard.search.loadingSrOnly')}
          </span>
        )}

        {queryState.kind === 'idle' && knownUnavailable && (
          <Text variant="muted" role="alert">
            {t('dashboard.search.unavailable')}
          </Text>
        )}

        {queryState.kind === 'unavailable' && (
          <Text variant="muted" role="alert">
            {t('dashboard.search.unavailable')}
          </Text>
        )}

        {queryState.kind === 'error' && (
          <Text variant="muted" role="alert">
            {t('dashboard.search.error')}
          </Text>
        )}

        {queryState.kind === 'success' && queryState.data.results.length === 0 && (
          <Text variant="muted">
            {t('dashboard.search.noResults', { query: queryState.data.query })}
          </Text>
        )}

        {queryState.kind === 'success' && queryState.data.results.length > 0 && (
          <ul className="space-y-3">
            {queryState.data.results.map((result) => (
              <li key={result.url}>
                <a
                  href={result.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sm font-medium text-brand-600 hover:underline dark:text-brand-400"
                >
                  {result.title}
                </a>
                <Text variant="muted">{result.snippet}</Text>
              </li>
            ))}
          </ul>
        )}
      </div>
    </WidgetCard>
  )
}
