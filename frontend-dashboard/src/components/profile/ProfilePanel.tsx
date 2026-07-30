import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowLeft, LogOut, Plus } from 'lucide-react'
import { useUserAuthContext } from '../../users/useUserAuthContext'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import { Heading } from '../ui/Heading'
import { Text } from '../ui/Text'

// A small, fixed palette rather than a free-text color picker — keeps
// every profile avatar visually consistent with this app's own
// oklch-based design tokens instead of an arbitrary user-chosen color.
const AVATAR_COLORS = [
  '#f87171',
  '#fb923c',
  '#facc15',
  '#4ade80',
  '#38bdf8',
  '#a78bfa',
  '#f472b6',
] as const
const DEFAULT_AVATAR_COLOR: string = AVATAR_COLORS[0]

const INPUT_CLASSES =
  'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50'

type PanelView =
  | { kind: 'list' }
  | { kind: 'login'; username: string; displayName: string }
  | { kind: 'create' }

function Avatar({ color, label }: { color: string; label: string }) {
  return (
    <span
      aria-hidden="true"
      className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white"
      style={{ background: color }}
    >
      {label.slice(0, 1).toUpperCase()}
    </span>
  )
}

// The profile switcher's dropdown, rendered by ProfileSwitcher only
// while open — same floating-surface pattern NotificationPanel already
// established. A small local state machine (list -> login/create ->
// back to list) rather than a separate route, since switching profiles
// should feel like one quick action, not a navigation.
export function ProfilePanel() {
  const { t } = useTranslation()
  const { state, login, createUser } = useUserAuthContext()
  const [view, setView] = useState<PanelView>({ kind: 'list' })
  const [password, setPassword] = useState('')
  const [username, setUsername] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [avatarColor, setAvatarColor] = useState(DEFAULT_AVATAR_COLOR)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(false)

  if (state.kind !== 'ready') return null

  const resetForms = () => {
    setPassword('')
    setUsername('')
    setDisplayName('')
    setAvatarColor(AVATAR_COLORS[0])
    setError(false)
  }

  const handleLoginSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (view.kind !== 'login') return
    setSubmitting(true)
    setError(false)
    login(view.username, password).catch(() => {
      setError(true)
      setSubmitting(false)
    })
  }

  const handleCreateSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitting(true)
    setError(false)
    createUser({ username, password, display_name: displayName, avatar_color: avatarColor }).catch(
      () => {
        setError(true)
        setSubmitting(false)
      },
    )
  }

  return (
    <div
      role="dialog"
      aria-label={t('profile.panel.title')}
      className="floating-surface absolute right-0 top-[46px] flex max-h-[420px] w-[300px] flex-col p-3"
      style={{ zIndex: 'var(--z-dropdown)' }}
    >
      {view.kind === 'list' && (
        <>
          <Heading level={3} className="mb-2 px-1">
            {t('profile.panel.title')}
          </Heading>
          <ul className="space-y-1">
            {state.users.map((user) => (
              <li key={user.id}>
                <button
                  type="button"
                  onClick={() => {
                    if (state.user?.id === user.id) return
                    resetForms()
                    setView({ kind: 'login', username: user.username, displayName: user.display_name })
                  }}
                  className="flex w-full items-center gap-2.5 rounded-xl px-2 py-1.5 text-left hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <Avatar color={user.avatar_color} label={user.display_name} />
                  <Text className="flex-1 truncate font-medium">{user.display_name}</Text>
                  {state.user?.id === user.id && (
                    <Text variant="caption" className="text-brand-600 dark:text-brand-400">
                      {t('profile.panel.active')}
                    </Text>
                  )}
                </button>
              </li>
            ))}
          </ul>

          <button
            type="button"
            onClick={() => {
              resetForms()
              setView({ kind: 'create' })
            }}
            className="mt-1 flex items-center gap-2.5 rounded-xl px-2 py-1.5 text-left hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <span className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-full border border-dashed border-slate-400 text-slate-400 dark:border-slate-600">
              <Plus className="h-4 w-4" aria-hidden="true" />
            </span>
            <Text className="font-medium">{t('profile.panel.addProfile')}</Text>
          </button>

          {state.authenticated && (
            <ProfileLogoutButton />
          )}
        </>
      )}

      {view.kind === 'login' && (
        <form onSubmit={handleLoginSubmit} className="flex flex-col gap-3">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setView({ kind: 'list' })}
              aria-label={t('profile.panel.back')}
              className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <Heading level={3}>{view.displayName}</Heading>
          </div>
          <label htmlFor="profile-login-password" className="sr-only">
            {t('profile.panel.passwordLabel')}
          </label>
          <input
            id="profile-login-password"
            type="password"
            autoFocus
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder={t('profile.panel.passwordLabel')}
            autoComplete="current-password"
            className={INPUT_CLASSES}
          />
          {error && (
            <Text role="alert" className="text-red-500 dark:text-red-400">
              {t('profile.panel.loginError')}
            </Text>
          )}
          <Button type="submit" loading={submitting} disabled={!password.trim()}>
            {t('profile.panel.signIn')}
          </Button>
        </form>
      )}

      {view.kind === 'create' && (
        <form onSubmit={handleCreateSubmit} className="flex flex-col gap-3">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setView({ kind: 'list' })}
              aria-label={t('profile.panel.back')}
              className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <Heading level={3}>{t('profile.panel.addProfile')}</Heading>
          </div>
          <label htmlFor="profile-create-display-name" className="sr-only">
            {t('profile.panel.displayNameLabel')}
          </label>
          <input
            id="profile-create-display-name"
            type="text"
            autoFocus
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
            placeholder={t('profile.panel.displayNameLabel')}
            className={INPUT_CLASSES}
          />
          <label htmlFor="profile-create-username" className="sr-only">
            {t('profile.panel.usernameLabel')}
          </label>
          <input
            id="profile-create-username"
            type="text"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            placeholder={t('profile.panel.usernameLabel')}
            autoComplete="username"
            className={INPUT_CLASSES}
          />
          <label htmlFor="profile-create-password" className="sr-only">
            {t('profile.panel.passwordLabel')}
          </label>
          <input
            id="profile-create-password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder={t('profile.panel.passwordLabel')}
            autoComplete="new-password"
            className={INPUT_CLASSES}
          />
          <div className="flex items-center gap-2">
            {AVATAR_COLORS.map((color) => (
              <button
                key={color}
                type="button"
                onClick={() => setAvatarColor(color)}
                aria-label={t('profile.panel.chooseColor', { color })}
                aria-pressed={avatarColor === color}
                className="h-6 w-6 rounded-full ring-offset-2 ring-offset-white transition-shadow dark:ring-offset-slate-900"
                style={{
                  background: color,
                  boxShadow: avatarColor === color ? '0 0 0 2px var(--aria-h1)' : 'none',
                }}
              />
            ))}
          </div>
          {error && (
            <Text role="alert" className="text-red-500 dark:text-red-400">
              {t('profile.panel.createError')}
            </Text>
          )}
          <Button
            type="submit"
            loading={submitting}
            disabled={!username.trim() || !password.trim() || !displayName.trim()}
          >
            {t('profile.panel.createAndSignIn')}
          </Button>
        </form>
      )}
    </div>
  )
}

function ProfileLogoutButton() {
  const { t } = useTranslation()
  const { logout } = useUserAuthContext()
  const [loggingOut, setLoggingOut] = useState(false)

  return (
    <Button
      type="button"
      variant="secondary"
      size="sm"
      className="mt-2"
      loading={loggingOut}
      onClick={() => {
        setLoggingOut(true)
        logout().catch(() => setLoggingOut(false))
      }}
    >
      <LogOut className="mr-1.5 h-4 w-4" aria-hidden="true" />
      {t('profile.panel.logOut')}
    </Button>
  )
}
