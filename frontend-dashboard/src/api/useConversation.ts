import { useCallback, useEffect, useRef, useState } from 'react'
import {
  conversationWebSocketUrl,
  parseConversationMessage,
  speakText,
  triggerListening,
} from './conversation'
import type { PipelineState } from './conversation'

export type ConnectionState = 'connecting' | 'open' | 'closed' | 'error'

export interface TranscriptEntry {
  id: number
  text: string
  trigger: 'audio' | 'manual'
}

// Session-only, capped — no server-side history exists (see
// docs/features/014_Conversation_UI.md); a long-running session shouldn't
// grow this list forever.
const MAX_TRANSCRIPT_ENTRIES = 20

export interface UseConversationResult {
  connectionState: ConnectionState
  pipelineState: PipelineState
  transcript: TranscriptEntry[]
  errorMessage: string | null
  isSpeaking: boolean
  triggerListening: () => Promise<void>
}

export function useConversation(): UseConversationResult {
  const [connectionState, setConnectionState] = useState<ConnectionState>('connecting')
  const [pipelineState, setPipelineState] = useState<PipelineState>('idle')
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([])
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [isSpeaking, setIsSpeaking] = useState(false)
  const nextEntryId = useRef(0)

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

  const trigger = useCallback(async () => {
    await triggerListening()
  }, [])

  return {
    connectionState,
    pipelineState,
    transcript,
    errorMessage,
    isSpeaking,
    triggerListening: trigger,
  }
}
