import { useCallback, useEffect, useRef, useState } from 'react'
import {
  CONVERSATION_WS_URL,
  speak,
  triggerWakeWord,
  type ConversationServerMessage,
  type StatusMessage,
} from './conversation'
import { useTranslation } from '../i18n/useTranslation'
import { detectCapabilities } from '../voice/capabilities'
import { buildCapabilityReportMessage, type SessionConfigMessage } from '../voice/voiceSessionClient'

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
  sessionConfig: SessionConfigMessage | null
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
  const { t } = useTranslation()
  // Read via a ref, not a callback dependency: `t`'s identity changes
  // whenever the language setting changes (see i18n/I18nProvider.tsx), and
  // this hook's callbacks/effects form a dependency chain ending in the
  // WebSocket-connect effect — putting `t` in any of those deps would tear
  // down and reconnect a live socket just because the user changed a
  // display-language setting. A ref decouples "which text is currently
  // correct" from "when callbacks/effects are recreated".
  const tRef = useRef(t)
  tRef.current = t

  const [connectionState, setConnectionState] = useState<ConnectionState>('connecting')
  const [voiceState, setVoiceState] = useState<VoiceState>('idle')
  const [statusSnapshot, setStatusSnapshot] = useState<StatusMessage | null>(null)
  const [sessionConfig, setSessionConfig] = useState<SessionConfigMessage | null>(null)
  const [turns, setTurns] = useState<ConversationTurn[]>([])
  const [liveMessage, setLiveMessage] = useState(() =>
    tRef.current('conversation.status.connectingToPipeline'),
  )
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
        setLiveMessage(tRef.current('conversation.status.noSpeechDetected'))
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
          setLiveMessage(tRef.current('conversation.status.ready'))
        }
        audio.onended = cleanup
        audio.onerror = cleanup
        audio.onplay = () => {
          setVoiceState('speaking')
          setLiveMessage(tRef.current('conversation.status.speaking', { text }))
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
        setLiveMessage(tRef.current('conversation.status.speakUnavailable'))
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
        setLiveMessage(tRef.current('conversation.status.listening'))
        armListeningTimeout()
        return
      }
      if (message.type === 'transcript') {
        clearListeningTimeout()
        addTurn('user', message.text)
        setVoiceState('thinking')
        setLiveMessage(tRef.current('conversation.status.heardThinking', { text: message.text }))
        void handleSpokenResponse(message.text)
        return
      }
      if (message.type === 'session_config') {
        // 052_Cloud_Voice_Endpoints (052e/052f): negotiated in reply to
        // the capability_report this hook sends on connect (see the
        // socket.onopen handler below). Stored for introspection/future
        // consumers — mode is negotiated and reported accurately, but no
        // separate private-audio-delivery channel exists yet (see
        // VoiceSessionManager's own docstring), so nothing else in this
        // hook changes behavior based on it today.
        setSessionConfig(message)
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
        setLiveMessage(tRef.current('conversation.status.ready'))
        // 052_Cloud_Voice_Endpoints (052e/052f): opting into capability
        // negotiation. A connection that never sends this gets the
        // pre-052 behavior — see docs/architecture/04_API_GUIDELINES.md's
        // own documented contract. Best-effort: detectCapabilities() is
        // synchronous and side-effect-free, so this can't meaningfully
        // fail, but a send on an already-closing socket still could.
        try {
          socket?.send(JSON.stringify(buildCapabilityReportMessage(detectCapabilities())))
        } catch {
          // Ignored — session_config just never arrives; every other
          // behavior (status/listening_started/transcript) is unaffected.
        }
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
        setLiveMessage(tRef.current('conversation.status.disconnectedReconnecting'))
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
    setLiveMessage(tRef.current('conversation.status.listening'))
    armListeningTimeout()
    try {
      await triggerWakeWord()
    } catch {
      clearListeningTimeout()
      setVoiceState('idle')
      setLiveMessage(tRef.current('conversation.status.couldNotReachBackend'))
    }
  }, [armListeningTimeout, clearListeningTimeout])

  return {
    connectionState,
    voiceState,
    statusSnapshot,
    sessionConfig,
    turns,
    liveMessage,
    speakUnavailable,
    startListening,
  }
}
