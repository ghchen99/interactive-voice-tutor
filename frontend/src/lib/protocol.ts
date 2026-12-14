/** WebSocket protocol shared with the voice gateway (backend/src/voice/session.py).
 *
 * Tutor audio arrives as binary frames: a 4-byte little-endian turn id followed by
 * 24 kHz mono PCM16, streamed as it is synthesized. */

import type { WidgetContracts } from "@/lib/widgets.gen"

export type * from "@/lib/widgets.gen"

/** Split a binary tutor audio frame into its turn id and PCM samples. */
export function parseAudioFrame(frame: ArrayBuffer): { turnId: number; pcm: Int16Array } {
  return { turnId: new DataView(frame).getUint32(0, true), pcm: new Int16Array(frame, 4) }
}

export type MarkStatus = "correct" | "incorrect" | "partial" | "hint"

export interface Mark {
  status: MarkStatus
  comment: string
}

export interface Feedback {
  summary: string
  marks: Record<string, Mark>
}

/** Widget contracts are generated from the backend registry (contracts/widgets.schema.json). */
export type WidgetName = keyof WidgetContracts
export type WidgetProps<W extends WidgetName> = WidgetContracts[W]["props"]
export type WidgetResponse<W extends WidgetName> = WidgetContracts[W]["response"]

export interface WidgetItem<W extends WidgetName> {
  id: string
  widget: W
  title: string
  topic: string
  props: WidgetProps<W>
  feedback?: Feedback
}

export type CanvasItem = { [W in WidgetName]: WidgetItem<W> }[WidgetName]

/** Structured student work sent back to the tutor instead of screenshots. */
export type CanvasResponse = WidgetResponse<WidgetName>

export type ServerMessage =
  | { type: "session.ready"; thread_id: string; input_sample_rate: number; output_sample_rate: number }
  | { type: "transcript.partial"; text: string }
  | { type: "transcript.final"; text: string; turn_id: number }
  | { type: "tutor.text"; turn_id: number; text: string }
  | { type: "tutor.done"; turn_id: number }
  | { type: "tutor.pause"; turn_id: number }
  | { type: "tutor.resume"; turn_id: number }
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
