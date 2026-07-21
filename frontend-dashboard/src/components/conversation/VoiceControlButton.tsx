import { Mic } from 'lucide-react'
import { Button } from '../ui/Button'
import { Text } from '../ui/Text'
import type { PipelineState } from '../../api/conversation'

export interface VoiceControlButtonProps {
  pipelineState: PipelineState
  disconnected: boolean
  micCaptureSupported: boolean
  isRecording: boolean
  onStart: () => void
  onStop: () => void
}

// When the browser can do mic capture (see api/micCapture.ts), this is a
// toggle: tap to start recording, tap again to stop and upload
// (POST /api/v1/conversation/listen). Otherwise it falls back to 011's
// existing server-mic trigger endpoint, a single tap with no stop step.
// Disabled while the pipeline isn't idle, since 012's capture window
// can't usefully overlap another.
export function VoiceControlButton({
  pipelineState,
  disconnected,
  micCaptureSupported,
  isRecording,
  onStart,
  onStop,
}: VoiceControlButtonProps) {
  const busy = pipelineState !== 'idle'
  const handleClick = isRecording ? onStop : onStart

  const label = isRecording ? 'Recording… (tap to stop)' : busy ? 'Listening…' : 'Press to talk'

  return (
    <div className="space-y-1">
      <Button
        type="button"
        onClick={handleClick}
        disabled={disconnected || (busy && !isRecording)}
        loading={busy && !isRecording}
      >
        <Mic aria-hidden="true" className="h-4 w-4" />
        {label}
      </Button>
      {!micCaptureSupported && (
        <Text variant="muted">
          Using the server's microphone — browser mic capture needs HTTPS or localhost.
        </Text>
      )}
    </div>
  )
}
