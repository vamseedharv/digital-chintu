import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { ProfileSwitcher } from '../../components/profile/ProfileSwitcher'
import { UserAuthContext } from '../../users/UserAuthContext'
import type { UserAuthContextValue, UserAuthState } from '../../users/UserAuthContext'

const ALICE = { id: 1, username: 'alice', display_name: 'Alice', avatar_color: '#ff0000', created_at: '2026-01-01T00:00:00Z' }
const BOB = { id: 2, username: 'bob', display_name: 'Bob', avatar_color: '#00ff00', created_at: '2026-01-01T00:00:00Z' }

function makeContextValue(overrides: Partial<UserAuthContextValue> = {}): UserAuthContextValue {
  const readyState: UserAuthState = {
    kind: 'ready',
    available: true,
    authenticated: false,
    user: null,
    users: [ALICE, BOB],
  }
  return {
    state: readyState,
    login: vi.fn().mockResolvedValue(undefined),
    logout: vi.fn().mockResolvedValue(undefined),
    createUser: vi.fn().mockResolvedValue(undefined),
    refresh: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  }
}

function renderSwitcher(value: UserAuthContextValue) {
  function Providers({ children }: { children: ReactNode }) {
    return <UserAuthContext.Provider value={value}>{children}</UserAuthContext.Provider>
  }
  return render(<ProfileSwitcher />, { wrapper: Providers })
}

describe('ProfileSwitcher', () => {
  it('renders nothing while the auth status is still loading', () => {
    const { container } = renderSwitcher(makeContextValue({ state: { kind: 'loading' } }))

    expect(container).toBeEmptyDOMElement()
  })

  it('shows a generic icon when nobody is logged in', () => {
    renderSwitcher(makeContextValue())

    expect(screen.getByRole('button', { name: 'Switch profile' })).toBeInTheDocument()
  })

  it("shows the active user's initial when logged in", () => {
    renderSwitcher(
      makeContextValue({
        state: { kind: 'ready', available: true, authenticated: true, user: ALICE, users: [ALICE, BOB] },
      }),
    )

    expect(screen.getByRole('button', { name: 'Alice' })).toBeInTheDocument()
  })

  it('opens the panel on click, listing every profile and an add-profile tile', async () => {
    const user = userEvent.setup()
    renderSwitcher(makeContextValue())

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))

    expect(screen.getByRole('dialog', { name: 'Profiles' })).toBeInTheDocument()
    expect(screen.getByText('Alice')).toBeInTheDocument()
    expect(screen.getByText('Bob')).toBeInTheDocument()
    expect(screen.getByText('Add profile')).toBeInTheDocument()
  })

  it('closes the panel on Escape', async () => {
    const user = userEvent.setup()
    renderSwitcher(makeContextValue())

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('clicking a profile shows a password prompt and submitting calls login', async () => {
    const login = vi.fn().mockResolvedValue(undefined)
    const user = userEvent.setup()
    renderSwitcher(makeContextValue({ login }))

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))
    await user.click(screen.getByText('Alice'))

    const passwordField = screen.getByLabelText('Password')
    await user.type(passwordField, 'hunter22')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(login).toHaveBeenCalledWith('alice', 'hunter22')
  })

  it('shows an error message when login fails', async () => {
    const login = vi.fn().mockRejectedValue(new Error('nope'))
    const user = userEvent.setup()
    renderSwitcher(makeContextValue({ login }))

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))
    await user.click(screen.getByText('Alice'))
    await user.type(screen.getByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Incorrect password.')
    })
  })

  it('clicking the already-active profile does not open the login form', async () => {
    const user = userEvent.setup()
    renderSwitcher(
      makeContextValue({
        state: { kind: 'ready', available: true, authenticated: true, user: ALICE, users: [ALICE, BOB] },
      }),
    )

    await user.click(screen.getByRole('button', { name: 'Alice' }))
    await user.click(screen.getByText('Alice'))

    expect(screen.queryByLabelText('Password')).not.toBeInTheDocument()
  })

  it('"Add profile" shows the create form and submitting calls createUser', async () => {
    const createUser = vi.fn().mockResolvedValue(undefined)
    const user = userEvent.setup()
    renderSwitcher(makeContextValue({ createUser }))

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))
    await user.click(screen.getByText('Add profile'))

    await user.type(screen.getByLabelText('Display name'), 'Charlie')
    await user.type(screen.getByLabelText('Username'), 'charlie')
    await user.type(screen.getByLabelText('Password'), 'hunter22')
    await user.click(screen.getByRole('button', { name: 'Create profile & sign in' }))

    expect(createUser).toHaveBeenCalledWith({
      username: 'charlie',
      password: 'hunter22',
      display_name: 'Charlie',
      avatar_color: '#f87171',
    })
  })

  it('shows an error message when creating a profile fails', async () => {
    const createUser = vi.fn().mockRejectedValue(new Error('taken'))
    const user = userEvent.setup()
    renderSwitcher(makeContextValue({ createUser }))

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))
    await user.click(screen.getByText('Add profile'))
    await user.type(screen.getByLabelText('Display name'), 'Charlie')
    await user.type(screen.getByLabelText('Username'), 'alice')
    await user.type(screen.getByLabelText('Password'), 'hunter22')
    await user.click(screen.getByRole('button', { name: 'Create profile & sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Could not create that profile — the username may already be taken.',
      )
    })
  })

  it('shows a log-out button when authenticated, and clicking it calls logout', async () => {
    const logout = vi.fn().mockResolvedValue(undefined)
    const user = userEvent.setup()
    renderSwitcher(
      makeContextValue({
        state: { kind: 'ready', available: true, authenticated: true, user: ALICE, users: [ALICE, BOB] },
        logout,
      }),
    )

    await user.click(screen.getByRole('button', { name: 'Alice' }))
    await user.click(screen.getByRole('button', { name: 'Log out' }))

    expect(logout).toHaveBeenCalledTimes(1)
  })

  it('does not show a log-out button when nobody is authenticated', async () => {
    const user = userEvent.setup()
    renderSwitcher(makeContextValue())

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))

    expect(screen.queryByRole('button', { name: 'Log out' })).not.toBeInTheDocument()
  })

  it('the back button returns from the login form to the list', async () => {
    const user = userEvent.setup()
    renderSwitcher(makeContextValue())

    await user.click(screen.getByRole('button', { name: 'Switch profile' }))
    await user.click(screen.getByText('Alice'))
    expect(screen.getByLabelText('Password')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Back' }))

    expect(screen.queryByLabelText('Password')).not.toBeInTheDocument()
    expect(screen.getByText('Add profile')).toBeInTheDocument()
  })
})
