// The Listening screen's bouncing waveform bars — nine bars with staggered
// heights/durations/delays, ported 1:1 from the source design's `bars`
// array (`[120,70,150,90,160,100,140,80,110].map(...)`).
const BAR_HEIGHTS = [120, 70, 150, 90, 160, 100, 140, 80, 110]

export function BarVisualizer() {
  return (
    <div aria-hidden="true" className="flex h-14 items-end gap-1.5">
      {BAR_HEIGHTS.map((height, index) => (
        <div
          key={index}
          className="w-[7px] rounded"
          style={{
            height: `${height / 3}px`,
            background:
              'linear-gradient(oklch(0.75 0.18 var(--aria-h1)), oklch(0.55 0.15 var(--aria-h2)))',
            animation: `aria-barbounce calc(${(0.9 + (index % 3) * 0.15).toFixed(2)}s * var(--aria-motion)) ease-in-out infinite ${(index * 0.08).toFixed(2)}s`,
          }}
        />
      ))}
    </div>
  )
}
