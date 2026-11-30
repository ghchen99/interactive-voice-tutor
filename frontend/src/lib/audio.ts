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

export class PcmPlayer {
  private ctx: AudioContext
  private playHead = 0
  private sources = new Set<AudioBufferSourceNode>()
  onIdle?: () => void

  constructor(ctx: AudioContext) {
    this.ctx = ctx
  }

  get playing() {
    return this.sources.size > 0
  }

  enqueue(pcm: Int16Array, sampleRate: number) {
    if (!pcm.length) return
    const buffer = this.ctx.createBuffer(1, pcm.length, sampleRate)
    const channel = buffer.getChannelData(0)
    for (let i = 0; i < pcm.length; i++) channel[i] = pcm[i] / 0x8000
    const source = this.ctx.createBufferSource()
    source.buffer = buffer
    source.connect(this.ctx.destination)
    this.playHead = Math.max(this.playHead, this.ctx.currentTime)
    source.start(this.playHead)
    this.playHead += buffer.duration
    this.sources.add(source)
    source.onended = () => {
      this.sources.delete(source)
      if (!this.sources.size) this.onIdle?.()
    }
  }

  stop() {
    for (const source of this.sources) {
      try {
        source.stop()
      } catch {
        // Already stopped.
      }
    }
    this.sources.clear()
    this.playHead = 0
  }
}
