import { useCallback, useEffect, useReducer, useRef } from "react"

import { MicCapture, PcmPlayer } from "@/lib/audio"
import { parseAudioFrame } from "@/lib/protocol"
import type { CanvasItem, CanvasResponse, ClientMessage, ServerMessage } from "@/lib/protocol"

export type SessionStatus = "idle" | "connecting" | "listening" | "thinking" | "speaking"

export interface TranscriptEntry {
  id: string
  role: "student" | "tutor" | "system"
  text: string
}

interface State {
  status: SessionStatus
  micAvailable: boolean
  muted: boolean
  partial: string
  transcript: TranscriptEntry[]
  items: CanvasItem[]
  activeItemId: string | null
  responses: Record<string, CanvasResponse>
  error: string | null
}

type Action =
  | { type: "status"; status: SessionStatus }
  | { type: "mic"; available: boolean }
  | { type: "muted"; muted: boolean }
  | { type: "partial"; text: string }
  | { type: "student"; turnId: number; text: string }
  | { type: "tutor"; turnId: number; text: string }
  | { type: "system"; text: string }
  | { type: "upsert"; item: CanvasItem }
  | { type: "feedback"; itemId: string; feedback: CanvasItem["feedback"] }
  | { type: "remove"; itemId: string }
  | { type: "select"; itemId: string }
  | { type: "response"; itemId: string; response: CanvasResponse }
  | { type: "error"; message: string | null }

const initialState: State = {
  status: "idle",
  micAvailable: true,
  muted: false,
  partial: "",
  transcript: [],
  items: [],
  activeItemId: null,
  responses: {},
  error: null,
}

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "status":
      return { ...state, status: action.status }
    case "mic":
      return { ...state, micAvailable: action.available }
    case "muted":
      return { ...state, muted: action.muted }
    case "partial":
      return { ...state, partial: action.text }
    case "student":
      return {
        ...state,
        partial: "",
        transcript: [...state.transcript, { id: `s-${action.turnId}`, role: "student", text: action.text }],
      }
    case "tutor": {
      const id = `t-${action.turnId}`
      const existing = state.transcript.some((entry) => entry.id === id)
      const transcript = existing
        ? state.transcript.map((entry) => (entry.id === id ? { ...entry, text: `${entry.text} ${action.text}` } : entry))
        : [...state.transcript, { id, role: "tutor" as const, text: action.text }]
      return { ...state, transcript }
    }
    case "system":
      return {
        ...state,
        transcript: [...state.transcript, { id: `x-${crypto.randomUUID()}`, role: "system", text: action.text }],
      }
    case "upsert": {
      const exists = state.items.some((item) => item.id === action.item.id)
      const items = exists
        ? state.items.map((item) => (item.id === action.item.id ? action.item : item))
        : [...state.items, action.item]
      // A replaced item starts fresh, matching the backend which clears its stored response.
      const { [action.item.id]: _replaced, ...responses } = state.responses
      return { ...state, items, responses, activeItemId: action.item.id }
    }
    case "feedback":
      return {
        ...state,
        items: state.items.map((item) => (item.id === action.itemId ? { ...item, feedback: action.feedback } : item)),
        activeItemId: action.itemId,
      }
    case "remove": {
      const items = state.items.filter((item) => item.id !== action.itemId)
      const activeItemId = state.activeItemId === action.itemId ? (items.at(-1)?.id ?? null) : state.activeItemId
      return { ...state, items, activeItemId }
    }
    case "select":
      return { ...state, activeItemId: action.itemId }
    case "response":
      return { ...state, responses: { ...state.responses, [action.itemId]: action.response } }
    case "error":
      return { ...state, error: action.message }
  }
}

const RESPONSE_DEBOUNCE_MS = 300
// The tutor often marks work and shows the next question in the same turn, so later canvas
// changes wait until the marks have been visible for this long.
const FEEDBACK_HOLD_MS = 2500

type CanvasMessage = Extract<ServerMessage, { type: "canvas.upsert" | "canvas.feedback" | "canvas.remove" }>

export function useTutorSession() {
  const [state, dispatch] = useReducer(reducer, initialState)
  const ws = useRef<WebSocket | null>(null)
  const audioCtx = useRef<AudioContext | null>(null)
  const mic = useRef<MicCapture | null>(null)
  const player = useRef<PcmPlayer | null>(null)
  const outputRate = useRef(24_000)
  const cancelledTurns = useRef(new Set<number>())
  const latestTurn = useRef(0)
  const paused = useRef(false)
  const pendingResponses = useRef(new Map<string, CanvasResponse>())
  const flushTimer = useRef<number | undefined>(undefined)
  const levelListeners = useRef(new Set<(level: number) => void>())
  const canvasQueue = useRef<CanvasMessage[]>([])
  const holdUntil = useRef(0)
  const holdTimer = useRef<number | undefined>(undefined)

  const send = useCallback((message: ClientMessage) => {
    if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(message))
  }, [])

  const flushResponses = useCallback(() => {
    window.clearTimeout(flushTimer.current)
    for (const [itemId, response] of pendingResponses.current) {
      send({ type: "canvas.update", item_id: itemId, response })
    }
    pendingResponses.current.clear()
  }, [send])

  const applyCanvas = useCallback((message: CanvasMessage) => {
    switch (message.type) {
      case "canvas.upsert":
        pendingResponses.current.delete(message.item.id)
        dispatch({ type: "upsert", item: message.item })
        break
      case "canvas.feedback":
        dispatch({ type: "feedback", itemId: message.item_id, feedback: message.feedback })
        holdUntil.current = performance.now() + FEEDBACK_HOLD_MS
        break
      case "canvas.remove":
        dispatch({ type: "remove", itemId: message.item_id })
        break
    }
  }, [])

  const drainCanvas = useCallback(
    function drain() {
      window.clearTimeout(holdTimer.current)
      holdTimer.current = undefined
      while (canvasQueue.current.length > 0) {
        const wait = holdUntil.current - performance.now()
        if (wait > 0) {
          holdTimer.current = window.setTimeout(drain, wait)
          return
        }
        applyCanvas(canvasQueue.current.shift()!)
      }
    },
    [applyCanvas],
  )

  const resetCanvasQueue = useCallback(() => {
    window.clearTimeout(holdTimer.current)
    holdTimer.current = undefined
    canvasQueue.current = []
    holdUntil.current = 0
  }, [])

  const handleMessage = useCallback((message: ServerMessage) => {
    switch (message.type) {
      case "session.ready":
        outputRate.current = message.output_sample_rate
        dispatch({ type: "status", status: "listening" })
        break
      case "transcript.partial":
        dispatch({ type: "partial", text: message.text })
        break
      case "transcript.final":
        // A new student turn makes any earlier reply still playing obsolete.
        latestTurn.current = message.turn_id
        paused.current = false
        player.current?.stop()
        dispatch({ type: "student", turnId: message.turn_id, text: message.text })
        dispatch({ type: "status", status: "thinking" })
        break
      case "tutor.text":
        if (!cancelledTurns.current.has(message.turn_id)) {
          dispatch({ type: "tutor", turnId: message.turn_id, text: message.text })
        }
        break
      case "tutor.done":
        if (!player.current?.playing) dispatch({ type: "status", status: "listening" })
        break
      case "tutor.pause":
        paused.current = true
        player.current?.pause()
        dispatch({ type: "status", status: "listening" })
        break
      case "tutor.resume":
        paused.current = false
        player.current?.resume()
        if (player.current?.playing) dispatch({ type: "status", status: "speaking" })
        break
      case "tutor.interrupted":
        cancelledTurns.current.add(message.turn_id)
        paused.current = false
        player.current?.stop()
        dispatch({ type: "status", status: "listening" })
        break
      case "canvas.upsert":
      case "canvas.feedback":
      case "canvas.remove":
        canvasQueue.current.push(message)
        drainCanvas()
        break
      case "error":
        dispatch({ type: "error", message: message.message })
        break
    }
  }, [drainCanvas])

  const handleAudio = useCallback((frame: ArrayBuffer) => {
    const { turnId, pcm } = parseAudioFrame(frame)
    if (turnId < latestTurn.current || cancelledTurns.current.has(turnId)) return
    player.current?.enqueue(pcm, outputRate.current)
    if (!paused.current) dispatch({ type: "status", status: "speaking" })
  }, [])

  const stop = useCallback(() => {
    const socket = ws.current
    ws.current = null
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: "session.stop" }))
    socket?.close()
    resetCanvasQueue()
    mic.current?.stop()
    mic.current = null
    player.current?.stop()
    void audioCtx.current?.close()
    audioCtx.current = null
    dispatch({ type: "status", status: "idle" })
    dispatch({ type: "partial", text: "" })
  }, [resetCanvasQueue])

  const start = useCallback(async () => {
    dispatch({ type: "error", message: null })
    dispatch({ type: "status", status: "connecting" })
    cancelledTurns.current.clear()
    latestTurn.current = 0
    paused.current = false
    const ctx = new AudioContext()
    audioCtx.current = ctx
    player.current = new PcmPlayer(ctx)
    player.current.onIdle = () => dispatch({ type: "status", status: "listening" })

    const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/voice`)
    ws.current = socket
    socket.binaryType = "arraybuffer"
    socket.onmessage = (event) => {
      if (event.data instanceof ArrayBuffer) handleAudio(event.data)
      else handleMessage(JSON.parse(event.data) as ServerMessage)
    }
    socket.onclose = () => {
      if (ws.current !== socket) return
      dispatch({ type: "system", text: "Session ended." })
      stop()
    }
    socket.onerror = () => dispatch({ type: "error", message: "Could not reach the voice gateway on port 8000." })

    const capture = new MicCapture(
      ctx,
      16_000,
      (pcm) => {
        if (socket.readyState === WebSocket.OPEN) socket.send(pcm)
      },
      (level) => levelListeners.current.forEach((listener) => listener(level)),
    )
    try {
      await capture.start()
      mic.current = capture
      dispatch({ type: "mic", available: true })
    } catch {
      dispatch({ type: "mic", available: false })
      dispatch({ type: "system", text: "Microphone unavailable, so type to the tutor instead." })
    }
  }, [handleAudio, handleMessage, stop])

  useEffect(() => stop, [stop])

  const sendText = useCallback(
    (text: string) => {
      flushResponses()
      send({ type: "user.text", text })
    },
    [flushResponses, send],
  )

  const updateResponse = useCallback(
    (itemId: string, response: CanvasResponse) => {
      dispatch({ type: "response", itemId, response })
      pendingResponses.current.set(itemId, response)
      window.clearTimeout(flushTimer.current)
      flushTimer.current = window.setTimeout(flushResponses, RESPONSE_DEBOUNCE_MS)
    },
    [flushResponses],
  )

  const submitItem = useCallback(
    (item: CanvasItem) => {
      flushResponses()
      send({ type: "canvas.submit", item_id: item.id, title: item.title })
    },
    [flushResponses, send],
  )

  const toggleMute = useCallback(() => {
    const muted = !state.muted
    mic.current?.setMuted(muted)
    dispatch({ type: "muted", muted })
  }, [state.muted])

  const onMicLevel = useCallback((listener: (level: number) => void) => {
    levelListeners.current.add(listener)
    return () => {
      levelListeners.current.delete(listener)
    }
  }, [])

  const selectItem = useCallback((itemId: string) => dispatch({ type: "select", itemId }), [])
  const dismissError = useCallback(() => dispatch({ type: "error", message: null }), [])

  return {
    ...state,
    connected: state.status !== "idle" && state.status !== "connecting",
    start,
    stop,
    sendText,
    updateResponse,
    submitItem,
    toggleMute,
    onMicLevel,
    selectItem,
    dismissError,
  }
}

export type TutorSession = ReturnType<typeof useTutorSession>
