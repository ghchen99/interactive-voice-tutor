/** WebSocket protocol shared with the voice gateway (backend/src/voice/session.py).
 *
 * Tutor audio arrives as binary frames: a 4-byte little-endian turn id followed by
 * 24 kHz mono PCM16, streamed as it is synthesized. */

/** Split a binary tutor audio frame into its turn id and PCM samples. */
export function parseAudioFrame(frame: ArrayBuffer): { turnId: number; pcm: Int16Array } {
  return { turnId: new DataView(frame).getUint32(0, true), pcm: new Int16Array(frame, 4) }
}

export type Subject = "maths" | "physics" | "chemistry" | "biology" | "computing" | "general"

export type MarkStatus = "correct" | "incorrect" | "partial" | "hint"

export interface Mark {
  status: MarkStatus
  comment: string
}

export interface Feedback {
  summary: string
  marks: Record<string, Mark>
}

export interface SceneElement {
  kind: "line" | "arrow" | "circle" | "ellipse" | "rect" | "polygon" | "polyline" | "text" | "slot"
  id?: string
  x: number
  y: number
  x2?: number
  y2?: number
  r?: number
  rx?: number
  ry?: number
  width?: number
  height?: number
  points?: [number, number][]
  text?: string
  size?: number
  anchor?: "start" | "middle" | "end"
  fill?: string
  stroke?: string
  dashed?: boolean
}

export interface CodeTest {
  name: string
  code: string
}

export interface Question {
  id: string
  prompt: string
  options: string[]
}

interface BaseItem<K extends string, S> {
  id: string
  kind: K
  title: string
  subject: Subject
  spec: S
  feedback?: Feedback
}

export type WorkingItem = BaseItem<"working", { prompt: string }>
export type CodeItem = BaseItem<
  "code",
  { language: "python"; instructions: string; starter_code: string; tests: CodeTest[] }
>
export type DiagramItem = BaseItem<"diagram", { elements: SceneElement[]; description: string }>
export type TableItem = BaseItem<"table", { columns: string[]; rows: string[][] }>
export type QuestionsItem = BaseItem<"questions", { questions: Question[] }>

export type CanvasItem = WorkingItem | CodeItem | DiagramItem | TableItem | QuestionsItem

export interface TestResult {
  name: string
  passed: boolean
  message?: string
}

/** Structured student work sent back to the tutor instead of screenshots. */
export type CanvasResponse =
  | { lines: string[] }
  | { code: string; stdout?: string; stderr?: string; tests?: TestResult[] }
  | { labels: Record<string, string> }
  | { cells: Record<string, string> }
  | { answers: Record<string, string> }

export type ServerMessage =
  | { type: "session.ready"; thread_id: string; input_sample_rate: number; output_sample_rate: number }
  | { type: "transcript.partial"; text: string }
  | { type: "transcript.final"; text: string; turn_id: number }
  | { type: "tutor.text"; turn_id: number; text: string }
  | { type: "tutor.done"; turn_id: number }
  | { type: "tutor.interrupted"; turn_id: number }
  | { type: "canvas.upsert"; turn_id: number; item: CanvasItem }
  | { type: "canvas.feedback"; turn_id: number; item_id: string; feedback: Feedback }
  | { type: "canvas.remove"; turn_id: number; item_id: string }
  | { type: "error"; message: string }

export type ClientMessage =
  | { type: "user.text"; text: string }
  | { type: "canvas.update"; item_id: string; response: CanvasResponse }
  | { type: "canvas.submit"; item_id: string; title: string }
  | { type: "session.stop" }
