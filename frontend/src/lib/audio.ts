/** Microphone capture (16 kHz PCM16) and gapless playback of streamed PCM16 audio. */

// Batches 20 ms frames so the socket carries ~50 messages/s instead of one per 128-sample quantum.
const CAPTURE_WORKLET = `
class Capture extends AudioWorkletProcessor {
  constructor() {
    super()
    this.frame = new Float32Array(Math.round(sampleRate / 50))
    this.filled = 0
  }
  process(inputs) {
    const channel = inputs[0][0]
    if (!channel) return true
    let offset = 0
    while (offset < channel.length) {
      const count = Math.min(channel.length - offset, this.frame.length - this.filled)
      this.frame.set(channel.subarray(offset, offset + count), this.filled)
      this.filled += count
      offset += count
      if (this.filled === this.frame.length) {
        this.port.postMessage(this.frame.slice(0))
        this.filled = 0
      }
    }
    return true
  }
}
registerProcessor("capture", Capture)
`

export function downsampleToPcm16(input: Float32Array, fromRate: number, toRate: number): Int16Array<ArrayBuffer> {
  const ratio = fromRate / toRate
  const output = new Int16Array(Math.floor(input.length / ratio))
  for (let i = 0; i < output.length; i++) {
    const start = Math.floor(i * ratio)
    const end = Math.min(Math.floor((i + 1) * ratio), input.length)
    let sum = 0
    for (let j = start; j < end; j++) sum += input[j]
    const sample = Math.max(-1, Math.min(1, sum / Math.max(1, end - start)))
    output[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff
  }
  return output
}

export class MicCapture {
  private stream?: MediaStream
  private node?: AudioWorkletNode
  private ctx: AudioContext
  private targetRate: number
  private onChunk: (pcm: Int16Array<ArrayBuffer>) => void
  private onLevel?: (level: number) => void

  constructor(
    ctx: AudioContext,
    targetRate: number,
    onChunk: (pcm: Int16Array<ArrayBuffer>) => void,
    onLevel?: (level: number) => void,
  ) {
    this.ctx = ctx
    this.targetRate = targetRate
    this.onChunk = onChunk
    this.onLevel = onLevel
  }

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    })
    const url = URL.createObjectURL(new Blob([CAPTURE_WORKLET], { type: "application/javascript" }))
    await this.ctx.audioWorklet.addModule(url)
    URL.revokeObjectURL(url)
    this.node = new AudioWorkletNode(this.ctx, "capture")
    this.node.port.onmessage = (event: MessageEvent<Float32Array>) => {
      const samples = event.data
      if (this.onLevel) {
        let peak = 0
        for (const s of samples) peak = Math.max(peak, Math.abs(s))
        this.onLevel(peak)
      }
      this.onChunk(downsampleToPcm16(samples, this.ctx.sampleRate, this.targetRate))
    }
    this.ctx.createMediaStreamSource(this.stream).connect(this.node)
  }

  setMuted(muted: boolean) {
    this.stream?.getAudioTracks().forEach((track) => (track.enabled = !muted))
  }

  stop() {
    this.node?.disconnect()
    this.stream?.getTracks().forEach((track) => track.stop())
  }
}

// One continuous sample queue with linear resampling that carries state across chunks, so
// streamed 100 ms chunks join seamlessly. Separate AudioBufferSourceNodes are resampled one
// by one and click at every boundary.
const PLAYBACK_WORKLET = `
class Playback extends AudioWorkletProcessor {
  constructor() {
    super()
    this.reset()
    this.port.onmessage = ({ data }) => {
      if (data.type === "clear") return this.reset()
      if (data.type === "pause" || data.type === "resume") {
        this.paused = data.type === "pause"
        return
      }
      this.chunks.push(data.samples)
      this.step = data.rate / sampleRate
      this.lastId = data.id
      this.active = true
    }
  }
  reset() {
    this.chunks = []
    this.offset = 0
    this.a = 0
    this.b = 0
    this.frac = 1
    this.step = 0.5
    this.active = false
    this.paused = false
  }
  pull() {
    while (this.chunks.length) {
      const chunk = this.chunks[0]
      if (this.offset < chunk.length) return chunk[this.offset++]
      this.chunks.shift()
      this.offset = 0
    }
    return undefined
  }
  process(_inputs, outputs) {
    const out = outputs[0][0]
    if (this.paused) {
      // Hold the queue (and the resampler state) so playback resumes exactly where it stopped.
      out.fill(0)
      return true
    }
    for (let i = 0; i < out.length; i++) {
      while (this.frac >= 1) {
        const sample = this.pull()
        if (sample === undefined) break
        this.a = this.b
        this.b = sample
        this.frac -= 1
      }
      if (this.frac >= 1) {
        out[i] = 0
        continue
      }
      out[i] = this.a + (this.b - this.a) * this.frac
      this.frac += this.step
    }
    if (this.active && this.frac >= 1 && !this.chunks.length) {
      this.active = false
      this.port.postMessage(this.lastId)
    }
    return true
  }
}
registerProcessor("playback", Playback)
`

export class PcmPlayer {
  private node?: AudioWorkletNode
  private ready: Promise<void>
  private lastId = 0
  private queued = false
  onIdle?: () => void

  constructor(ctx: AudioContext) {
    const url = URL.createObjectURL(new Blob([PLAYBACK_WORKLET], { type: "application/javascript" }))
    this.ready = ctx.audioWorklet.addModule(url).then(() => {
      URL.revokeObjectURL(url)
      const node = new AudioWorkletNode(ctx, "playback", { numberOfInputs: 0, outputChannelCount: [1] })
      node.connect(ctx.destination)
      node.port.onmessage = (event: MessageEvent<number>) => {
        // Ignore idle reports that raced with chunks still in flight to the worklet.
        if (event.data !== this.lastId || !this.queued) return
        this.queued = false
        this.onIdle?.()
      }
      this.node = node
    })
  }

  get playing() {
    return this.queued
  }

  enqueue(pcm: Int16Array, sampleRate: number) {
    if (!pcm.length) return
    const samples = new Float32Array(pcm.length)
    for (let i = 0; i < pcm.length; i++) samples[i] = pcm[i] / 0x8000
    const id = ++this.lastId
    this.queued = true
    void this.ready.then(() => this.node?.port.postMessage({ samples, rate: sampleRate, id }, [samples.buffer]))
  }

  /** Hold playback without dropping queued audio, e.g. while a possible barge-in is confirmed. */
  pause() {
    void this.ready.then(() => this.node?.port.postMessage({ type: "pause" }))
  }

  resume() {
    void this.ready.then(() => this.node?.port.postMessage({ type: "resume" }))
  }

  stop() {
    this.queued = false
    void this.ready.then(() => this.node?.port.postMessage({ type: "clear" }))
  }
}
