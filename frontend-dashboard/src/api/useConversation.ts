import { useCallback, useEffect, useRef, useState } from 'react'
import {
  conversationWebSocketUrl,
  parseConversationMessage,
  speakText,
  triggerListening,
  uploadUtterance,
} from './conversation'
import type { PipelineState } from './conversation'
import { MicRecorder, isMicCaptureSupported } from './micCapture'

export type ConnectionState = 'connecting' | 'open' | 'closed' | 'error'

export interface TranscriptEntry {
  id: number
  text: string
  trigger: 'audio' | 'manual' | 'browser'
}

// Session-only, capped — no server-side history exists (see
// docs/features/014_Conversation_UI.md); a long-running session shouldn't
// grow this list forever.
const MAX_TRANSCRIPT_ENTRIES = 20

// Safety net so a forgotten "stop" doesn't leave the mic open forever.
const MAX_RECORDING_MS = 15_000

export interface UseConversationResult {
  connectionState: ConnectionState
  pipelineState: PipelineState
  transcript: TranscriptEntry[]
  errorMessage: string | null
  isSpeaking: boolean
  micCaptureSupported: boolean
  isRecording: boolean
  startPushToTalk: () => Promise<void>
  stopPushToTalk: () => Promise<void>
}

export function useConversation(): UseConversationResult {
  const [connectionState, setConnectionState] = useState<ConnectionState>('connecting')
  const [pipelineState, setPipelineState] = useState<PipelineState>('idle')
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([])
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [isRecording, setIsRecording] = useState(false)
  const nextEntryId = useRef(0)
  const [micCaptureSupported] = useState(isMicCaptureSupported)
  const recorderRef = useRef<MicRecorder | null>(null)
  const autoStopTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    // Guards against a stale connection's callbacks firing after this
    // effect has already been cleaned up — React StrictMode's dev-mode
    // double-invoke (mount -> cleanup -> mount again) closes the first
    // WebSocket, but its "close" event arrives *asynchronously* and could
    // otherwise overwrite state the second, still-live connection already
    // set. Same "cancelled" pattern useHealth.ts/useSettings.ts already use
    // for their own fetch effects.
    let active = true
    const socket = new WebSocket(conversationWebSocketUrl())

    socket.onopen = () => {
      if (active) setConnectionState('open')
    }
    socket.onclose = () => {
      if (active) setConnectionState('closed')
    }
    socket.onerror = () => {
      if (active) setConnectionState('error')
    }

    socket.onmessage = (event: MessageEvent<string>) => {
      if (!active) return
      const message = parseConversationMessage(event.data)
      if (!message) return

      switch (message.type) {
        case 'state':
          setPipelineState(message.state)
          if (message.state !== 'idle') setErrorMessage(null)
          break
        case 'transcript':
          setTranscript((prev) =>
            [
              ...prev,
              { id: nextEntryId.current++, text: message.text, trigger: message.trigger },
            ].slice(-MAX_TRANSCRIPT_ENTRIES),
          )
          break
        case 'speak':
          setIsSpeaking(true)
          speakText(message.text)
            .then((blob) => {
              if (!active) return undefined
              const url = URL.createObjectURL(blob)
              const audio = new Audio(url)
              audio.onended = () => {
                setIsSpeaking(false)
                URL.revokeObjectURL(url)
              }
              return audio.play()
            })
            .catch(() => {
              if (active) setIsSpeaking(false)
            })
          break
        case 'error':
          setErrorMessage(message.message)
          break
      }
    }

    return () => {
      active = false
      socket.close()
    }
  }, [])

  const stopPushToTalk = useCallback(async () => {
    if (autoStopTimerRef.current !== null) {
      clearTimeout(autoStopTimerRef.current)
      autoStopTimerRef.current = null
    }
    const recorder = recorderRef.current
    if (!recorder) return
    recorderRef.current = null
    setIsRecording(false)
    try {
      const pcm = await recorder.stop()
      await uploadUtterance(pcm)
    } catch {
      setErrorMessage('Failed to upload the recorded audio.')
    }
  }, [])

  const startPushToTalk = useCallback(async () => {
    if (!micCaptureSupported) {
      // Falls back to the server's own microphone — see
      // docs/features/014_Conversation_UI.md's secure-context limitation.
      await triggerListening()
      return
    }
    try {
      recorderRef.current = await MicRecorder.start()
      setIsRecording(true)
      autoStopTimerRef.current = setTimeout(() => {
        void stopPushToTalk()
      }, MAX_RECORDING_MS)
    } catch {
      setErrorMessage('Microphone access was denied or unavailable.')
    }
  }, [micCaptureSupported, stopPushToTalk])

  return {
    connectionState,
    pipelineState,
    transcript,
    errorMessage,
    isSpeaking,
    micCaptureSupported,
    isRecording,
    startPushToTalk,
    stopPushToTalk,
  }
}
