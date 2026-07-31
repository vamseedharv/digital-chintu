import { renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useBrowserWakeWord } from '../../voice/useBrowserWakeWord'
import { MicrophoneUnavailable } from '../../voice/audioCapture'
import * as conversationApi from '../../api/conversation'
import * as sttApi from '../../api/stt'
import type { WakeWordDetection } from '../../voice/wakeWordPipeline'

const startMicrophoneCaptureMock = vi.fn()
const pipelineLoadMock = vi.fn()

vi.mock('../../voice/audioCapture', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../voice/audioCapture')>()
  return {
    ...actual,
    startMicrophoneCapture: (...args: unknown[]) => startMicrophoneCaptureMock(...args),
  }
})

vi.mock('../../voice/wakeWordPipeline', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../voice/wakeWordPipeline')>()
  return {
    ...actual,
    WakeWordPipeline: { load: (...args: unknown[]) => pipelineLoadMock(...args) },
  }
})

vi.mock('../../api/conversation', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/conversation')>()
  return { ...actual, triggerClientWake: vi.fn() }
})

vi.mock('../../api/stt', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/stt')>()
  return { ...actual, transcribeAudio: vi.fn() }
})

// A frame's contents don't matter to this fake — only its identity, used
// to look up a scripted detection result.
function makeFrame(): Int16Array {
  return new Int16Array(1280)
}

function createFakeCapture() {
  const queue: Int16Array[] = []
  let resolveNext: (() => void) | null = null
  let stopped = false

  async function* frames(): AsyncIterable<Int16Array> {
    while (!stopped) {
      const next = queue.shift()
      if (next) {
        yield next
        continue
      }
      await new Promise<void>((resolve) => {
        resolveNext = resolve
      })
    }
  }

  return {
    frames,
    stop: vi.fn(async () => {
      stopped = true
      resolveNext?.()
    }),
    pushFrame(frame: Int16Array) {
      queue.push(frame)
      resolveNext?.()
      resolveNext = null
    },
  }
}

function createFakePipeline(detections: Map<Int16Array, WakeWordDetection>) {
  return {
    processFrame: vi.fn(async (frame: Int16Array) => detections.get(frame) ?? null),
    dispose: vi.fn(async () => {}),
  }
}

const OPTIONS = { enabled: true, modelName: 'hey_jarvis', sensitivity: 0.5 }

describe('useBrowserWakeWord', () => {
  afterEach(() => {
    vi.clearAllMocks()
  })

  it('stays disabled and never requests the microphone when enabled is false', () => {
    const { result } = renderHook(() => useBrowserWakeWord({ ...OPTIONS, enabled: false }))

    expect(result.current.state).toBe('disabled')
    expect(startMicrophoneCaptureMock).not.toHaveBeenCalled()
  })

  it('progresses to listening once the mic and models are ready', async () => {
    const capture = createFakeCapture()
    startMicrophoneCaptureMock.mockResolvedValue(capture)
    pipelineLoadMock.mockResolvedValue(createFakePipeline(new Map()))

    const { result } = renderHook(() => useBrowserWakeWord(OPTIONS))

    await waitFor(() => {
      expect(result.current.state).toBe('listening')
    })
    expect(result.current.error).toBeNull()
  })

  it('reports an error state when microphone access is denied', async () => {
    startMicrophoneCaptureMock.mockRejectedValue(
      new MicrophoneUnavailable('microphone access denied'),
    )

    const { result } = renderHook(() => useBrowserWakeWord(OPTIONS))

    await waitFor(() => {
      expect(result.current.state).toBe('error')
    })
    expect(result.current.error).toMatch(/denied/)
  })

  it('reports an error state when model loading fails', async () => {
    startMicrophoneCaptureMock.mockResolvedValue(createFakeCapture())
    pipelineLoadMock.mockRejectedValue(new Error('network error'))

    const { result } = renderHook(() => useBrowserWakeWord(OPTIONS))

    await waitFor(() => {
      expect(result.current.state).toBe('error')
    })
  })

  it('on detection, reports it, captures an utterance, and uploads it', async () => {
    const capture = createFakeCapture()
    const wakeFrame = makeFrame()
    const detection: WakeWordDetection = { model: 'hey_jarvis', confidence: 0.9 }
    startMicrophoneCaptureMock.mockResolvedValue(capture)
    pipelineLoadMock.mockResolvedValue(createFakePipeline(new Map([[wakeFrame, detection]])))
    vi.mocked(conversationApi.triggerClientWake).mockResolvedValue({
      model: 'hey_jarvis',
      confidence: 0.9,
      trigger: 'browser',
      detected_at: new Date().toISOString(),
    })
    vi.mocked(sttApi.transcribeAudio).mockResolvedValue({ text: 'turn on the lights' })

    const { result } = renderHook(() => useBrowserWakeWord(OPTIONS))
    await waitFor(() => expect(result.current.state).toBe('listening'))

    capture.pushFrame(wakeFrame)

    await waitFor(() => {
      expect(conversationApi.triggerClientWake).toHaveBeenCalledWith('hey_jarvis', 0.9)
    })
    await waitFor(() => expect(result.current.state).toBe('capturing'))

    // Feed enough post-detection frames to complete the fixed-length
    // utterance capture (see UTTERANCE_SECONDS in the hook).
    for (let i = 0; i < 60; i += 1) {
      capture.pushFrame(makeFrame())
    }

    await waitFor(() => {
      expect(sttApi.transcribeAudio).toHaveBeenCalledTimes(1)
    })
    const [, options] = vi.mocked(sttApi.transcribeAudio).mock.calls[0]!
    expect(options).toEqual({ model: 'hey_jarvis', confidence: 0.9 })
    await waitFor(() => expect(result.current.state).toBe('listening'))
  })

  it('stops the capture and disposes the pipeline on unmount', async () => {
    const capture = createFakeCapture()
    const pipeline = createFakePipeline(new Map())
    startMicrophoneCaptureMock.mockResolvedValue(capture)
    pipelineLoadMock.mockResolvedValue(pipeline)

    const { result, unmount } = renderHook(() => useBrowserWakeWord(OPTIONS))
    await waitFor(() => expect(result.current.state).toBe('listening'))

    unmount()

    await waitFor(() => {
      expect(capture.stop).toHaveBeenCalled()
      expect(pipeline.dispose).toHaveBeenCalled()
    })
  })
})
