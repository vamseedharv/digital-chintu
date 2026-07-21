import { Mic } from 'lucide-react'
import { Button } from '../ui/Button'
import type { PipelineState } from '../../api/conversation'

export interface VoiceControlButtonProps {
  pipelineState: PipelineState
  disconnected: boolean
  onTrigger: () => void
}

// Push-to-talk fallback — reuses 011's existing trigger endpoint (see
// api/conversation.ts's triggerListening). Disabled while the pipeline
// isn't idle, since 012's capture window can't usefully overlap another.
export function VoiceControlButton({
  pipelineState,
  disconnected,
  onTrigger,
}: VoiceControlButtonProps) {
  const busy = pipelineState !== 'idle'

  return (
    <Button type="button" onClick={onTrigger} disabled={disconnected} loading={busy}>
      <Mic aria-hidden="true" className="h-4 w-4" />
      {busy ? 'Listening…' : 'Press to talk'}
    </Button>
  )
}
