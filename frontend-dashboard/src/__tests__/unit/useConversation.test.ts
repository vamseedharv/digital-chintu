import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useConversation } from '../../api/useConversation'
import * as conversationApi from '../../api/conversation'

class FakeWebSocket {
  static instances: FakeWebSocket[] = []
  url: string
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  closed = false
  sent: string[] = []

  constructor(url: string) {
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  send(data: string): void {
    this.sent.push(data)
  }

  close(): void {
    this.closed = true
    this.onclose?.()
  }

  triggerOpen(): void {
    this.onopen?.()
  }

  triggerMessage(data: unknown): void {
    this.onmessage?.({ data: JSON.stringify(data) })
  }
}

class FakeAudio {
  static instances: FakeAudio[] = []
  src = ''
  onplay: (() => void) | null = null
  onended: (() => void) | null = null
  onerror: (() => void) | null = null
  play = vi.fn(() => Promise.resolve())

  constructor() {
    FakeAudio.instances.push(this)
  }
}

vi.mock('../../api/conversation', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/conversation')>()
  return {
    ...actual,
    triggerWakeWord: vi.fn(),
    speak: vi.fn(),
  }
})

function latestSocket(): FakeWebSocket {
  const socket = FakeWebSocket.instances.at(-1)
  if (!socket) throw new Error('no FakeWebSocket instance was created')
  return socket
}

function latestAudio(): FakeAudio {
  const audio = FakeAudio.instances.at(-1)
  if (!audio) throw new Error('no FakeAudio instance was created')
  return audio
}

describe('useConversation', () => {
  beforeEach(() => {
    FakeWebSocket.instances = []
    FakeAudio.instances = []
    vi.stubGlobal('WebSocket', FakeWebSocket)
    vi.stubGlobal('Audio', FakeAudio)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  it('starts connecting, then reflects the socket opening', async () => {
    const { result } = renderHook(() => useConversation())

    expect(result.current.connectionState).toBe('connecting')

    act(() => {
      latestSocket().triggerOpen()
    })

    expect(result.current.connectionState).toBe('open')
    expect(result.current.voiceState).toBe('idle')
  })

  it('stores the status snapshot from a status message', () => {
    const { result } = renderHook(() => useConversation())
    const socket = latestSocket()

    act(() => {
      socket.triggerOpen()
      socket.triggerMessage({
        type: 'status',
        wake_word: { enabled: true, listening: false, model: null, reason: 'not started' },
        stt: { enabled: true, available: false, model: null, reason: 'not installed' },
        tts: { enabled: true, available: false, voice: null, reason: 'not installed' },
      })
    })

    expect(result.current.statusSnapshot?.stt.available).toBe(false)
  })

  it('moves to listening on a listening_started message', () => {
    const { result } = renderHook(() => useConversation())
    const socket = latestSocket()

    act(() => {
      socket.triggerOpen()
      socket.triggerMessage({
        type: 'listening_started',
        trigger: 'manual',
        detected_at: new Date().toISOString(),
      })
    })

    expect(result.current.voiceState).toBe('listening')
  })

  it('falls back to idle if no transcript ever arrives (STT unavailable or silence)', () => {
    vi.useFakeTimers()
    try {
      const { result } = renderHook(() => useConversation())
      const socket = latestSocket()

      act(() => {
        socket.triggerOpen()
        socket.triggerMessage({
          type: 'listening_started',
          trigger: 'manual',
          detected_at: new Date().toISOString(),
        })
      })
      expect(result.current.voiceState).toBe('listening')

      act(() => {
        vi.advanceTimersByTime(20_000)
      })

      expect(result.current.voiceState).toBe('idle')
      expect(result.current.liveMessage).toMatch(/no speech detected/i)
    } finally {
      vi.useRealTimers()
    }
  })

  it('a transcript arriving before the timeout cancels it', async () => {
    vi.useFakeTimers()
    try {
      const { result } = renderHook(() => useConversation())
      const socket = latestSocket()

      act(() => {
        socket.triggerOpen()
        socket.triggerMessage({
          type: 'listening_started',
          trigger: 'manual',
          detected_at: new Date().toISOString(),
        })
        socket.triggerMessage({
          type: 'transcript',
          text: 'hello',
          confidence: 0.9,
          transcribed_at: new Date().toISOString(),
          trigger: 'manual',
        })
      })
      expect(result.current.voiceState).toBe('thinking')

      act(() => {
        vi.advanceTimersByTime(20_000)
      })

      // The listening timeout must not fire and stomp on "thinking" —
      // it only ever reverts a state that's still "listening".
      expect(result.current.voiceState).not.toBe('idle')
    } finally {
      vi.useRealTimers()
    }
  })

  it('runs a full turn: transcript -> thinking -> speaking -> idle', async () => {
    const speakMock = vi.mocked(conversationApi.speak)
    speakMock.mockResolvedValue(new Blob(['fake-audio'], { type: 'audio/wav' }))

    const { result } = renderHook(() => useConversation())
    const socket = latestSocket()

    act(() => {
      socket.triggerOpen()
      socket.triggerMessage({
        type: 'transcript',
        text: 'turn on the lights',
        confidence: 0.9,
        transcribed_at: new Date().toISOString(),
        trigger: 'manual',
      })
    })

    expect(result.current.voiceState).toBe('thinking')
    expect(result.current.turns).toEqual([
      expect.objectContaining({ role: 'user', text: 'turn on the lights' }),
    ])

    await waitFor(() => {
      expect(result.current.turns).toHaveLength(2)
    })
    expect(result.current.turns[1]).toEqual(
      expect.objectContaining({ role: 'assistant', text: 'turn on the lights' }),
    )

    const audio = latestAudio()
    act(() => {
      audio.onplay?.()
    })
    expect(result.current.voiceState).toBe('speaking')

    act(() => {
      audio.onended?.()
    })
    expect(result.current.voiceState).toBe('idle')
  })

  it('falls back to idle with a note when speak() fails', async () => {
    const speakMock = vi.mocked(conversationApi.speak)
    speakMock.mockRejectedValue(new Error('503'))

    const { result } = renderHook(() => useConversation())
    const socket = latestSocket()

    act(() => {
      socket.triggerOpen()
      socket.triggerMessage({
        type: 'transcript',
        text: 'what time is it',
        confidence: 0.9,
        transcribed_at: new Date().toISOString(),
        trigger: 'audio',
      })
    })

    await waitFor(() => {
      expect(result.current.voiceState).toBe('idle')
    })
    expect(result.current.speakUnavailable).toBe(true)
    // No assistant turn was added — only the user's transcript.
    expect(result.current.turns).toHaveLength(1)
  })

  it('startListening calls triggerWakeWord and is a no-op unless idle', async () => {
    const triggerMock = vi.mocked(conversationApi.triggerWakeWord)
    triggerMock.mockResolvedValue({
      model: null,
      confidence: 1,
      trigger: 'manual',
      detected_at: new Date().toISOString(),
    })

    const { result } = renderHook(() => useConversation())
    act(() => {
      latestSocket().triggerOpen()
    })

    await act(async () => {
      await result.current.startListening()
    })

    expect(triggerMock).toHaveBeenCalledTimes(1)
    expect(result.current.voiceState).toBe('listening')

    // Already listening — a second call must not trigger again.
    await act(async () => {
      await result.current.startListening()
    })
    expect(triggerMock).toHaveBeenCalledTimes(1)
  })

  // --- 052_Cloud_Voice_Endpoints (052e/052f) capability negotiation -------

  it('sends a capability_report on connect', () => {
    renderHook(() => useConversation())
    const socket = latestSocket()

    act(() => {
      socket.triggerOpen()
    })

    expect(socket.sent).toHaveLength(1)
    const message = JSON.parse(socket.sent[0]!) as Record<string, unknown>
    expect(message).toMatchObject({ v: 1, type: 'capability_report' })
  })

  it('stores the session_config reply', () => {
    const { result } = renderHook(() => useConversation())
    const socket = latestSocket()

    act(() => {
      socket.triggerOpen()
      socket.triggerMessage({
        v: 1,
        type: 'session_config',
        mode: 'broadcast',
        stt_provider: 'whisper_cpp',
        audio_format: { sample_rate_hz: 16000, encoding: 'pcm16' },
      })
    })

    expect(result.current.sessionConfig).toEqual({
      v: 1,
      type: 'session_config',
      mode: 'broadcast',
      stt_provider: 'whisper_cpp',
      audio_format: { sample_rate_hz: 16000, encoding: 'pcm16' },
    })
  })

  it('reconnects after the socket closes', () => {
    vi.useFakeTimers()
    try {
      renderHook(() => useConversation())
      expect(FakeWebSocket.instances).toHaveLength(1)

      act(() => {
        const socket = latestSocket()
        socket.triggerOpen()
        socket.close()
      })

      act(() => {
        vi.advanceTimersByTime(3000)
      })

      expect(FakeWebSocket.instances).toHaveLength(2)
    } finally {
      vi.useRealTimers()
    }
  })

  it('closes the socket and stops reconnecting on unmount', () => {
    vi.useFakeTimers()
    try {
      const { unmount } = renderHook(() => useConversation())
      const socket = latestSocket()

      unmount()

      expect(socket.closed).toBe(true)

      act(() => {
        vi.advanceTimersByTime(5000)
      })
      expect(FakeWebSocket.instances).toHaveLength(1)
    } finally {
      vi.useRealTimers()
    }
  })
})
