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

  it('reports mic capture as unsupported in jsdom (no getUserMedia/MediaRecorder)', () => {
    const { result } = renderHook(() => useConversation())

    expect(result.current.micCaptureSupported).toBe(false)
  })

  it('startPushToTalk() falls back to the wake-word trigger endpoint when unsupported', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) })
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useConversation())

    await act(async () => {
      await result.current.startPushToTalk()
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/wake-word/trigger'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(result.current.isRecording).toBe(false)
  })

  it('closes the socket on unmount', () => {
    const { unmount } = renderHook(() => useConversation())
    const socket = latestSocket()

    unmount()

    expect(socket.closed).toBe(true)
  })
})

describe('useConversation with browser mic capture supported', () => {
  class FakeMediaStreamTrack {
    stop = vi.fn()
  }

  class FakeMediaStream {
    private tracks = [new FakeMediaStreamTrack()]
    getTracks(): FakeMediaStreamTrack[] {
      return this.tracks
    }
  }

  class FakeMediaRecorder {
    static instances: FakeMediaRecorder[] = []
    mimeType = 'audio/webm'
    ondataavailable: ((event: { data: Blob }) => void) | null = null
    onstop: (() => void) | null = null
    start = vi.fn()
    stop = vi.fn(() => {
      this.ondataavailable?.({ data: new Blob(['fake'], { type: 'audio/webm' }) })
      this.onstop?.()
    })

    constructor(public stream: FakeMediaStream) {
      FakeMediaRecorder.instances.push(this)
    }
  }

  class FakeAudioBuffer {
    constructor(
      public duration: number,
      private data: Float32Array,
    ) {}
    getChannelData(): Float32Array {
      return this.data
    }
  }

  class FakeAudioContext {
    decodeAudioData = vi.fn().mockResolvedValue(new FakeAudioBuffer(0.1, new Float32Array(10)))
    close = vi.fn().mockResolvedValue(undefined)
  }

  class FakeOfflineAudioContext {
    destination = {}
    startRendering = vi.fn().mockResolvedValue(new FakeAudioBuffer(0.1, new Float32Array(10)))
    createBufferSource(): { buffer: unknown; connect: () => void; start: () => void } {
      return { buffer: null, connect: vi.fn(), start: vi.fn() }
    }
    constructor(
      public channels: number,
      public length: number,
      public sampleRate: number,
    ) {}
  }

  let getUserMedia: ReturnType<typeof vi.fn>

  beforeEach(() => {
    FakeWebSocket.instances = []
    FakeMediaRecorder.instances = []
    vi.stubGlobal('WebSocket', FakeWebSocket)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) }))
    vi.stubGlobal('MediaRecorder', FakeMediaRecorder)
    vi.stubGlobal('AudioContext', FakeAudioContext)
    vi.stubGlobal('OfflineAudioContext', FakeOfflineAudioContext)
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    getUserMedia = vi.fn().mockResolvedValue(new FakeMediaStream())
    Object.defineProperty(navigator, 'mediaDevices', {
      value: { getUserMedia },
      configurable: true,
    })
    // jsdom's Blob doesn't implement arrayBuffer() (a real, standard Web
    // API every actual browser supports) — polyfilled here purely for the
    // test environment, same spirit as this file's existing
    // URL.createObjectURL/revokeObjectURL patches above.
    Blob.prototype.arrayBuffer = vi.fn().mockResolvedValue(new ArrayBuffer(8))
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    Object.defineProperty(window, 'isSecureContext', { value: false, configurable: true })
    delete (navigator as { mediaDevices?: unknown }).mediaDevices
  })

  it('reports mic capture as supported', () => {
    const { result } = renderHook(() => useConversation())

    expect(result.current.micCaptureSupported).toBe(true)
  })

  it('startPushToTalk() requests the mic and begins recording without an HTTP call', async () => {
    const { result } = renderHook(() => useConversation())

    await act(async () => {
      await result.current.startPushToTalk()
    })

    expect(getUserMedia).toHaveBeenCalledWith({ audio: true })
    expect(result.current.isRecording).toBe(true)
  })

  it('stopPushToTalk() uploads the resampled audio to /conversation/listen', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ accepted: true, reason: null }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useConversation())
    await act(async () => {
      await result.current.startPushToTalk()
    })

    await act(async () => {
      await result.current.stopPushToTalk()
    })

    expect(result.current.isRecording).toBe(false)
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/conversation/listen'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(FakeMediaRecorder.instances[0]?.stream.getTracks()[0]?.stop).toHaveBeenCalled()
  })

  it('stopPushToTalk() is a safe no-op when nothing is recording', async () => {
    const { result } = renderHook(() => useConversation())

    await act(async () => {
      await result.current.stopPushToTalk()
    })

    expect(result.current.isRecording).toBe(false)
  })

  it('sets errorMessage when getUserMedia is denied', async () => {
    getUserMedia.mockRejectedValueOnce(new Error('Permission denied'))
    const { result } = renderHook(() => useConversation())

    await act(async () => {
      await result.current.startPushToTalk()
    })

    expect(result.current.isRecording).toBe(false)
    expect(result.current.errorMessage).toBe('Microphone access was denied or unavailable.')
  })
})
