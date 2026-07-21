import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useConversation } from '../../api/useConversation'

class FakeWebSocket {
  static instances: FakeWebSocket[] = []
  url: string
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  closed = false

  constructor(url: string) {
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  close(): void {
    this.closed = true
  }

  emitOpen(): void {
    this.onopen?.()
  }

  emitMessage(data: unknown): void {
    this.onmessage?.({ data: JSON.stringify(data) })
  }

  emitRawMessage(raw: string): void {
    this.onmessage?.({ data: raw })
  }
}

class FakeAudio {
  onended: (() => void) | null = null
  src: string
  played = false

  constructor(src: string) {
    this.src = src
  }

  play(): Promise<void> {
    this.played = true
    return Promise.resolve()
  }
}

function latestSocket(): FakeWebSocket {
  const socket = FakeWebSocket.instances.at(-1)
  if (!socket) throw new Error('no FakeWebSocket was constructed')
  return socket
}

describe('useConversation', () => {
  beforeEach(() => {
    FakeWebSocket.instances = []
    vi.stubGlobal('WebSocket', FakeWebSocket)
    vi.stubGlobal('Audio', FakeAudio)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) }))
    URL.createObjectURL = vi.fn(() => 'blob:mock-url')
    URL.revokeObjectURL = vi.fn()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('starts connecting, idle, with no transcript', () => {
    const { result } = renderHook(() => useConversation())

    expect(result.current.connectionState).toBe('connecting')
    expect(result.current.pipelineState).toBe('idle')
    expect(result.current.transcript).toEqual([])
    expect(result.current.errorMessage).toBeNull()
  })

  it('transitions to open when the socket opens', () => {
    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().emitOpen())

    expect(result.current.connectionState).toBe('open')
  })

  it('transitions to closed when the socket closes', () => {
    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().onclose?.())

    expect(result.current.connectionState).toBe('closed')
  })

  it('transitions to error when the socket errors', () => {
    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().onerror?.())

    expect(result.current.connectionState).toBe('error')
  })

  it('updates pipelineState from a state message', () => {
    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().emitMessage({ type: 'state', state: 'listening' }))

    expect(result.current.pipelineState).toBe('listening')
  })

  it('appends a transcript entry from a transcript message', () => {
    const { result } = renderHook(() => useConversation())

    act(() =>
      latestSocket().emitMessage({ type: 'transcript', text: 'hello there', trigger: 'audio' }),
    )

    expect(result.current.transcript).toEqual([{ id: 0, text: 'hello there', trigger: 'audio' }])
  })

  it('caps the transcript at 20 entries, dropping the oldest', () => {
    const { result } = renderHook(() => useConversation())

    act(() => {
      for (let i = 0; i < 25; i++) {
        latestSocket().emitMessage({ type: 'transcript', text: `entry ${i}`, trigger: 'manual' })
      }
    })

    expect(result.current.transcript).toHaveLength(20)
    expect(result.current.transcript[0]?.text).toBe('entry 5')
    expect(result.current.transcript.at(-1)?.text).toBe('entry 24')
  })

  it('sets errorMessage from an error message', () => {
    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().emitMessage({ type: 'error', message: 'STT unavailable' }))

    expect(result.current.errorMessage).toBe('STT unavailable')
  })

  it('clears errorMessage once a non-idle state arrives', () => {
    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().emitMessage({ type: 'error', message: 'STT unavailable' }))
    expect(result.current.errorMessage).toBe('STT unavailable')

    act(() => latestSocket().emitMessage({ type: 'state', state: 'listening' }))

    expect(result.current.errorMessage).toBeNull()
  })

  it('ignores a malformed message without crashing or changing state', () => {
    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().emitRawMessage('not json'))
    act(() => latestSocket().emitMessage({ type: 'nonsense' }))

    expect(result.current.pipelineState).toBe('idle')
    expect(result.current.transcript).toEqual([])
  })

  it('fetches and plays audio on a speak message, tracking isSpeaking', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      blob: async () => new Blob(['fake audio'], { type: 'audio/wav' }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useConversation())

    act(() => latestSocket().emitMessage({ type: 'speak', text: 'hello there' }))
    expect(result.current.isSpeaking).toBe(true)

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/tts/speak'),
        expect.objectContaining({ method: 'POST' }),
      )
    })
  })

  it('triggerListening() posts to the wake-word trigger endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) })
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useConversation())

    await act(async () => {
      await result.current.triggerListening()
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/wake-word/trigger'),
      expect.objectContaining({ method: 'POST' }),
    )
  })

  it('closes the socket on unmount', () => {
    const { unmount } = renderHook(() => useConversation())
    const socket = latestSocket()

    unmount()

    expect(socket.closed).toBe(true)
  })
})
