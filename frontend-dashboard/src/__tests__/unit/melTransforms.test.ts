import { describe, expect, it } from 'vitest'
import {
  applyMelSpectrogramTransform,
  RollingFrameBuffer,
  splitIntoMelFrames,
} from '../../voice/melTransforms'

describe('applyMelSpectrogramTransform', () => {
  it('divides by 10 and adds 2 to every value', () => {
    const raw = new Float32Array([0, 10, -10, 5, -5])

    const result = applyMelSpectrogramTransform(raw)

    expect(Array.from(result)).toEqual([2, 3, 1, 2.5, 1.5])
  })

  it('returns an empty array for empty input', () => {
    expect(applyMelSpectrogramTransform(new Float32Array(0))).toHaveLength(0)
  })
})

describe('splitIntoMelFrames', () => {
  it('splits a flat array into melBins-wide rows', () => {
    const flat = new Float32Array([1, 2, 3, 4, 5, 6])

    const frames = splitIntoMelFrames(flat, 3)

    expect(frames).toHaveLength(2)
    expect(Array.from(frames[0]!)).toEqual([1, 2, 3])
    expect(Array.from(frames[1]!)).toEqual([4, 5, 6])
  })

  it('drops a trailing partial row', () => {
    const flat = new Float32Array([1, 2, 3, 4, 5])

    const frames = splitIntoMelFrames(flat, 3)

    expect(frames).toHaveLength(1)
  })
})

describe('RollingFrameBuffer', () => {
  it('is not ready until windowSize rows have been pushed', () => {
    const buffer = new RollingFrameBuffer(3, 1)

    buffer.push(new Float32Array([1]))
    buffer.push(new Float32Array([2]))
    expect(buffer.readyForWindow()).toBe(false)

    buffer.push(new Float32Array([3]))
    expect(buffer.readyForWindow()).toBe(true)
  })

  it('is not ready again until `step` new rows arrive after a window is taken', () => {
    const buffer = new RollingFrameBuffer(2, 3)
    buffer.push(new Float32Array([1]))
    buffer.push(new Float32Array([2]))
    buffer.push(new Float32Array([3]))
    expect(buffer.readyForWindow()).toBe(true)

    buffer.takeWindow(120)
    expect(buffer.readyForWindow()).toBe(false)

    buffer.push(new Float32Array([4]))
    buffer.push(new Float32Array([5]))
    expect(buffer.readyForWindow()).toBe(false)

    buffer.push(new Float32Array([6]))
    expect(buffer.readyForWindow()).toBe(true)
  })

  it('takeWindow returns the most recent windowSize rows, flattened row-major', () => {
    const buffer = new RollingFrameBuffer(2, 1)
    buffer.push(new Float32Array([1, 2]))
    buffer.push(new Float32Array([3, 4]))
    buffer.push(new Float32Array([5, 6]))

    const window = buffer.takeWindow(120)

    expect(Array.from(window)).toEqual([3, 4, 5, 6])
  })

  it('bounds memory to maxBufferedRows', () => {
    const buffer = new RollingFrameBuffer(2, 1)
    for (let i = 0; i < 10; i += 1) {
      buffer.push(new Float32Array([i]))
    }

    buffer.takeWindow(3)

    expect(buffer.bufferedRowCount).toBeLessThanOrEqual(3)
  })
})
