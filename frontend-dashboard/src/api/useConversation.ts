import { useCallback, useEffect, useRef, useState } from 'react'
import {
  CONVERSATION_WS_URL,
  speak,
  triggerWakeWord,
  type ConversationServerMessage,
  type StatusMessage,
} from './conversation'

export type VoiceState = 'idle' | 'listening' | 'thinking' | 'speaking'
export type ConnectionState = 'connecting' | 'open' | 'closed'

export interface ConversationTurn {
  id: string
  role: 'user' | 'assistant'
  text: string
  at: string
}

export interface UseConversationResult {
  connectionState: ConnectionState
  voiceState: VoiceState
  statusSnapshot: StatusMessage | null
  turns: ConversationTurn[]
  liveMessage: string
  speakUnavailable: boolean
  startListening: () => Promise<void>
}

const RECONNECT_DELAY_MS = 3000

// A generous upper bound on how long a real STT capture+transcribe cycle
// should ever take (default utterance capture is 5s server-side, see
// backend/app/core/config.py's `stt_utterance_seconds`, plus transcription
// time) — without this, "listening" had no way to end on its own if STT is
// unavailable or never produces a transcript, leaving the UI (and the
// disabled push-to-talk button) stuck indefinitely.
const LISTENING_TIMEOUT_MS = 20_000

function makeTurnId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

export function useConversation(): UseConversationResult {
  const [connectionState, setConnectionState] = useState<ConnectionState>('connecting')
  const [voiceState, setVoiceState] = useState<VoiceState>('idle')
  const [statusSnapshot, setStatusSnapshot] = useState<StatusMessage | null>(null)
  const [turns, setTurns] = useState<ConversationTurn[]>([])
  const [liveMessage, setLiveMessage] = useState('Connecting to the voice pipeline…')
  const [speakUnavailable, setSpeakUnavailable] = useState(false)

  const voiceStateRef = useRef<VoiceState>('idle')
  voiceStateRef.current = voiceState

  const audioRef = useRef<HTMLAudioElement | null>(null)
  if (audioRef.current === null && typeof Audio !== 'undefined') {
    audioRef.current = new Audio()
  }

  const listeningTimeoutRef = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  const clearListeningTimeout = useCallback(() => {
    if (listeningTimeoutRef.current !== undefined) {
      clearTimeout(listeningTimeoutRef.current)
      listeningTimeoutRef.current = undefined
    }
  }, [])

  const armListeningTimeout = useCallback(() => {
    clearListeningTimeout()
    listeningTimeoutRef.current = setTimeout(() => {
      if (voiceStateRef.current === 'listening') {
        setVoiceState('idle')
        setLiveMessage(
          'No speech detected — speech-to-text may be unavailable, or nothing was heard.',
        )
      }
    }, LISTENING_TIMEOUT_MS)
  }, [clearListeningTimeout])

  const addTurn = useCallback((role: ConversationTurn['role'], text: string) => {
    setTurns((prev) => [...prev, { id: makeTurnId(), role, text, at: new Date().toISOString() }])
  }, [])

  // No real assistant reply exists yet (015_Intent_Router hasn't started —
  // see CLAUDE.md/ROADMAP.md's Phase 3): this echoes the transcript back
  // through TTS purely to exercise the full listening -> thinking ->
  // speaking pipeline end-to-end. Swapping in a real reply later only
  // changes what text is passed in here.
  const handleSpokenResponse = useCallback(
    async (text: string) => {
      const audio = audioRef.current
      try {
        const blob = await speak(text)
        setSpeakUnavailable(false)
        addTurn('assistant', text)

        if (!audio) {
          setVoiceState('idle')
          return
        }
        const url = URL.createObjectURL(blob)
        audio.src = url
        const cleanup = () => {
          URL.revokeObjectURL(url)
          setVoiceState('idle')
          setLiveMessage('Ready.')
        }
        audio.onended = cleanup
        audio.onerror = cleanup
        audio.onplay = () => {
          setVoiceState('speaking')
          setLiveMessage(`Speaking: ${text}`)
        }
        try {
          await audio.play()
        } catch {
          // Autoplay blocked (common without a recent user gesture, e.g. a
          // real audio-driven wake rather than a button click) — the turn
          // still shows the text; nothing more to do without a manual replay
          // affordance, which is out of scope for this echo demonstration.
          cleanup()
        }
      } catch {
        setSpeakUnavailable(true)
        setVoiceState('idle')
        setLiveMessage('Transcribed, but a spoken reply is not available right now.')
      }
    },
    [addTurn],
  )

  const handleMessage = useCallback(
    (message: ConversationServerMessage) => {
      if (message.type === 'status') {
        setStatusSnapshot(message)
        return
      }
      if (message.type === 'listening_started') {
        setVoiceState('listening')
        setLiveMessage('Listening for your request.')
        armListeningTimeout()
        return
      }
      if (message.type === 'transcript') {
        clearListeningTimeout()
        addTurn('user', message.text)
        setVoiceState('thinking')
        setLiveMessage(`Heard: ${message.text}. Thinking.`)
        void handleSpokenResponse(message.text)
      }
    },
    [addTurn, handleSpokenResponse, clearListeningTimeout, armListeningTimeout],
  )

  useEffect(() => {
    let cancelled = false
    let socket: WebSocket | null = null
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined

    function connect() {
      if (cancelled) return
      setConnectionState('connecting')
      socket = new WebSocket(CONVERSATION_WS_URL)

      socket.onopen = () => {
        if (cancelled) return
        setConnectionState('open')
        setLiveMessage('Ready.')
      }
      socket.onmessage = (event) => {
        if (cancelled) return
        try {
          const message = JSON.parse(event.data as string) as ConversationServerMessage
          handleMessage(message)
        } catch {
          // Malformed frame — ignore rather than crash the UI.
        }
      }
      socket.onclose = () => {
        if (cancelled) return
        setConnectionState('closed')
        setLiveMessage('Disconnected from the voice pipeline. Reconnecting…')
        reconnectTimer = setTimeout(connect, RECONNECT_DELAY_MS)
      }
      socket.onerror = () => {
        socket?.close()
      }
    }

    connect()

    return () => {
      cancelled = true
      if (reconnectTimer) clearTimeout(reconnectTimer)
      socket?.close()
      clearListeningTimeout()
    }
  }, [handleMessage, clearListeningTimeout])

  const startListening = useCallback(async () => {
    if (voiceStateRef.current !== 'idle') return
    setVoiceState('listening')
    setLiveMessage('Listening for your request.')
    armListeningTimeout()
    try {
      await triggerWakeWord()
    } catch {
      clearListeningTimeout()
      setVoiceState('idle')
      setLiveMessage('Could not reach the backend to start listening.')
    }
  }, [armListeningTimeout, clearListeningTimeout])

  return {
    connectionState,
    voiceState,
    statusSnapshot,
    turns,
    liveMessage,
    speakUnavailable,
    startListening,
  }
}
