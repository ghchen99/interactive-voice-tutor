# Architecture: interactive voice tutor

Status: describes the code after the streaming latency pass, the any-topic widget pass and the
audio fixes, compared with [SPEC.md](./SPEC.md) and [TECH_STACK_SPEC.md](./TECH_STACK_SPEC.md).
§1–3 describe the solution; §4 lists what to do next.

Design goals:

1. **Low latency** from the end of student speech to the first tutor audio.
2. **Any topic, no hardcoded exercises.** Seals, music theory, coding, Chinese history,
   trading or machine learning all work without new code.
3. **Reuse mature components** for interactivity instead of hand-rolled UI.
4. **Generative but schema-safe.** The agent invents varied scenarios, but everything it sends
   to the UI validates, and the canvas is read as structured state, never screenshots.

---

## 1. Runtime topology

```mermaid
flowchart LR
  subgraph Browser
    Mic[MicCapture worklet<br/>20 ms PCM16 @ 16 kHz]
    Player[Playback worklet<br/>continuous queue, 24 kHz]
    UI[React + shadcn<br/>TutorPanel + CanvasWorkspace]
    Reg[Widget registry<br/>generated contract types]
    Py[Pyodide worker]
  end
  subgraph "Voice gateway (FastAPI :8000)"
    WS[VoiceSession /ws/voice]
    STT[Azure Speech STT]
    TTS[MAI-Voice-2<br/>2 pre-connected synthesizers]
  end
  subgraph "Agent Server (langgraph dev :2024)"
    G[create_agent tutor<br/>show_* tools from widget registry,<br/>checkers, packs, variety notes]
  end
  LLM[(Azure OpenAI<br/>Responses API)]
  Contracts[(contracts/widgets.schema.json)]

  Mic -- binary frames --> WS --> STT
  WS -- runs.stream SSE --> G <--> LLM
  G -- sentences + canvas events --> WS --> TTS
  WS -- JSON + binary turn_id+PCM16 --> UI
  UI --> Player
  UI --> Reg
  UI <--> Py
  UI -- canvas.update / submit --> WS
  Contracts -. generates TS types .-> Reg
  Contracts -. exported from .-> G
```

[dev.ps1](./dev.ps1) starts all three processes.

---

## 2. Voice path

| Stage | Implementation |
| --- | --- |
| Capture | AudioWorklet batches 20 ms frames, downsampled to 16 kHz PCM16 and sent as binary WebSocket frames ([audio.ts](./frontend/src/lib/audio.ts)). |
| Recognition | Azure Speech continuous recognition over a push stream ([stt.py](./backend/src/voice/stt.py)). Partials trigger barge-in; finals start a turn. |
| Agent | [agent_client.py](./backend/src/voice/agent_client.py) streams `messages-tuple` + `custom` events with `multitask_strategy="interrupt"`, splits sentences as tokens arrive, and flushes text when a tool call or new model call starts. The prompt asks for one spoken sentence before any tool call. |
| Synthesis | Two pre-connected MAI-Voice-2 synthesizers ([tts.py](./backend/src/voice/tts.py)) synthesize sentence N+1 while N plays, streaming 100 ms PCM chunks via `AudioDataStream`. Each chunk is copied out of the SDK's read buffer before the next read. |
| Pipeline | [session.py](./backend/src/voice/session.py) decouples agent tokens, per-sentence synthesis and an ordered sender with `asyncio.Queue`s. Cancelling a turn stops synthesizers and waits for worker threads. |
| Playback | A playback AudioWorklet keeps one continuous sample queue and resamples 24 kHz to the device rate with state carried across chunks, so chunk boundaries are seamless. It reports idle when drained and supports `clear` on barge-in. |
| Prompt caching | The system prompt is static; canvas state, checker verdicts and lesson notes are appended as a trailing `<canvas_state>` message. |

**Measured first-audio latency** (typed turns against live services):

| Turn | Before | After |
| --- | --- | --- |
| Canvas turn (“Help me solve 3x + 5 = 20”) | 5.6–5.9 s | 2.7–3.1 s |
| Follow-up answer, no canvas | 3.5–3.8 s | 3.1–3.7 s |
| Diagram turn (“Forces on a box on a slope”) | 7.1–7.3 s | 5.3–5.5 s |
| First text to first audio | 1.3–2.0 s | ~0.8 s (MAI’s fixed time to first audio) |

Known costs: MAI-Voice-2 has ~0.8 s fixed time to first audio (text-stream input was slower,
1.3–1.8 s, so sentence requests are kept); the Agent Server hop adds ~0.5 s; default reasoning
takes 0.5–1.0 s to the first token.

**Audio bugs fixed.** Syllable-rate stutter came from `carry + buffer[:size]`: when the read
filled the buffer, Python returned the SDK’s buffer object itself, which the next `read_data`
overwrote before the chunk was sent. A regression test in
[test_voice.py](./backend/tests/unit_tests/test_voice.py) covers it. Playback moved from one
`AudioBufferSourceNode` per chunk to the worklet queue above.

---

## 3. Canvas and teaching

### 3.1 Widget contracts

Widgets are **interaction primitives organised by representation**, not by subject. Each widget
in [widgets/](./backend/src/agent/widgets/) declares three Pydantic models: `args` (what the
model writes, including answers), `props` (what the browser receives) and `response` (what the
student sends back), plus optional `verdicts` and `summarize`.

- One typed `show_<widget>` tool is generated per widget. Typed tools gave the model better
  arguments than a single generic `show_widget`.
- [export_contracts.py](./backend/scripts/export_contracts.py) writes
  [contracts/widgets.schema.json](./contracts/widgets.schema.json); `npm run contracts`
  generates `frontend/src/lib/widgets.gen.ts`. A unit test fails on schema drift, and `tsc`
  fails if a widget has no renderer in [registry.ts](./frontend/src/components/canvas/registry.ts).
- Items are `{id, widget, title, topic, props}`. `topic` is free text. Answer keys and
  descriptions never leave the server.

| Widget | Student interaction | Component | Checked by |
| --- | --- | --- | --- |
| `card` | Read an explainer | Markdown-lite + KaTeX | — |
| `working` | One step per line | Inputs + KaTeX preview | sympy step equivalence when `equation` is set |
| `free_response` | Open answer | Textarea | Model, against a hidden rubric |
| `questions` | Multiple choice or typed | — | exact / numeric / algebra / open |
| `table` | Fill blank cells | — | exact or numeric |
| `order` | Drag into order | dnd-kit | Position match |
| `categorise` | Assign items to groups | Click-to-choose | Exact |
| `match` | Pair left with right | Select | Exact |
| `timeline` | Explore a scaled timeline, or order events with dates hidden | Custom + dnd-kit | Position match |
| `concept_map` | Fill hidden node or edge labels | React Flow + ELK auto-layout | Exact with spelling allowance |
| `chart` | Read line, bar, scatter or area data | Vega-Lite (spec compiled on the backend) | — |
| `diagram` | Fill label slots on a preset | SVG renderer | Exact |
| `code` (coding pack) | Edit and run Python with tests | CodeMirror + Pyodide | Test results |

`diagram` presets ([presets.py](./backend/src/agent/presets.py)): `function_graph`, `free_body`,
`neural_network` and `shapes` (raw coordinates, last resort). Concept maps and presets mean the
model normally never writes coordinates.

### 3.2 Schema safety

1. **Strict typed arguments.** Pydantic validation with discriminated unions for presets.
2. **Semantic checks.** For example: an answer must be among its options, edges must reference real nodes, maths must parse, scene elements must be in bounds, and slots must not overlap.
3. **Repair, then degrade.** The first failure returns a compact error for one retry; a second
   failure shows the same content as a `card`, so the lesson continues.
4. **Validated responses.** Client responses are checked against the response contract before
   they are summarised; unreadable ones are reported, not trusted.
5. **Unknown widgets** render an “unsupported” card in the browser.

### 3.3 Checking

[checkers.py](./backend/src/agent/checkers.py) provides exact matching (with `|` alternatives and a spelling
allowance), numeric tolerance, sympy algebraic equivalence, per-line step equivalence and order
matching. Student maths is restricted to maths characters and known function names, and parsed
with no builtins. `mark_work` applies the verdicts automatically as ticks and crosses; the model
adds hints and comments. Only “partial” details are shown, so marks never reveal answers.

### 3.4 Prompt, packs and variety

- The system prompt is subject-agnostic and tells the model to choose widgets by representation.
- [packs.py](./backend/src/agent/packs.py) holds optional domain packs (maths, sciences, coding,
  machine learning, history, music, markets, nature, languages). `load_packs` adds guidance to the
  trailing state message and unlocks pack tools (`show_code`). Any topic works without a pack.
- [variety.py](./backend/src/agent/variety.py) records recent activities and adds lesson notes
  suggesting unused representations and a scenario seed.

### 3.5 Verified

Live runs on seals, Chinese dynasties, neural networks, a price chart, chords and Python produced
fitting widgets with no schema errors. In the browser, order and working submissions received
correct automatic marks, and concept-map slots, drag-and-drop and Vega charts rendered correctly.

---

## 4. Future work

Ordered roughly by value relative to effort within each area.

### 4.0 Priority: natural interruptions

Being able to cut in on the tutor is central to a voice tutor, and the current barge-in is crude.

| Problem today | Fix |
| --- | --- |
| Any STT partial (one word, background audio, echo of the tutor) immediately cancels the turn, and the tutor never resumes after a false alarm. | **Pause, confirm, then cancel or resume.** On the first partial, the browser ducks or pauses playback straight away. The interruption is confirmed after about 300 ms of sustained speech, at least two words, or a non-empty final; only then does the gateway cancel the run. If it is not confirmed within about 800 ms, playback resumes where it stopped. This is the same pattern as LiveKit’s minimum interruption duration and words, and the Realtime API’s `speech_started` truncation. |
| The stored AI message contains the whole reply, including sentences the student never heard, so the model believes it said them. | **Record only what was heard.** Audio arrives about 37 times faster than real time, so only the browser knows the playback position. The playback worklet counts samples per sentence (`tutor.text` marks the boundaries) and the client sends `tutor.played {turn_id, text, ms}` on interruption. The gateway replaces the last AI message through `threads.update_state` with the heard text plus an `[interrupted]` note. |
| Echo of the tutor’s voice triggers barge-in without headphones. | Keep browser echo cancellation, ignore partials that match the sentence currently playing, or move to server VAD with echo cancellation (Voice Live). |
| The tutor restarts from scratch after an interruption. | Use the heard-text marker in the prompt so the model acknowledges the interruption and answers the new question instead of repeating itself. |

Measure the false-interruption rate and the time from interruption to silence with the turn telemetry in §4.1.

### 4.1 Latency and voice

| Item | Notes |
| --- | --- |
| Turn telemetry | Per-turn timestamps (`speech_end`, `stt_final`, `llm_first_token`, `tts_first_byte`, `client_play_start`, tool calls) with OpenTelemetry spans (TECH_STACK_SPEC §3). Today’s numbers are one-off probes. |
| Endpointing | Set `Speech_SegmentationSilenceTimeoutMs` to about 300–500 ms or use semantic end-of-turn detection; optionally start the model speculatively on stable partials. |
| Reasoning effort | Try `reasoning={"effort": "low"}` (~0.5 s to the first token); `minimal` is unsupported on this deployment. A fast talker model plus the current model as thinker is the larger version. |
| In-process graph | Run the compiled graph inside the gateway, or the WebSocket inside the Agent Server, to remove the ~0.5 s hop. |
| Incremental canvas state | Send only changed items in `<canvas_state>`, not the whole canvas every call. |
| Speech-to-speech spike | Azure OpenAI Realtime or Voice Live (server VAD, echo cancellation) with the same widget tools, LangGraph as thinker. Also compare a Flash TTS voice. |
| Config | Separate `AZURE_SPEECH_KEY`; configurable endpoint, region and voice; co-locate Speech, OpenAI and the gateway. |
| Resampling | Downsample the mic in the capture worklet instead of on the main thread. |

### 4.2 Teaching quality

| Item | Notes |
| --- | --- |
| Lesson state and hint ladder | Add `objective`, `stage`, `hint_level`, `misconceptions` and `evidence` to `TutorState`, with a small policy node that chooses the next move and representation (SPEC §6–7, FR-05.1). |
| Backend-sampled parameters | Seeded numbers and datasets chosen under constraints, with answers computed by sympy or domain engines, so the model never writes authoritative maths answers and exercises never repeat. |
| Cited facts | Retrieval with citations for factual recall (dates, species facts) and a `cited_fact` checker, instead of model memory. |
| Rubric judge | A separate judge call for `free_response`, returned as advisory feedback with confidence. |
| Activity bank | Versioned YAML activities with `find_activity(topic, level, objective)`, validated in CI against the registry; generation stays the default for open topics. |

### 4.3 Widgets and canvas

| Item | Notes |
| --- | --- |
| `map` | MapLibre or Leaflet with GeoJSON via `data_ref` (ranges, territories, trade routes). |
| `media` | Audio, video and images with cue points; Wikimedia Commons search with licence metadata. |
| Labelled images | Curated assets with pre-annotated hotspots, the only images used for marked labelling. |
| `data_ref` tools | `get_dataset`, `find_image` and similar, so large data goes by reference. |
| Capability packs | Music (abcjs or VexFlow, Tone.js, tonal checker), ML (TF.js playground, embeddings), markets (lightweight-charts, paper-trading engine), maths (MathLive, Compute Engine, JSXGraph or Mafs), SQL (sql.js or DuckDB-WASM). |
| Shared surface | tldraw (check its licence) or Excalidraw hosting widgets, with `focus` and `highlight` so the tutor can point while speaking. |
| Bundle size | ELK makes the concept-map chunk ~1.7 MB (lazy-loaded); run it in a web worker or switch to dagre if load time matters. |

### 4.4 Robustness and spec gaps

| Item | Notes |
| --- | --- |
| Reconnect and resume | `session.resume{thread_id}` (FR-05.2); a new socket currently creates a new thread. |
| Contract version handshake | Send `CONTRACT_VERSION` in `session.ready` and refuse mismatched clients. |
| Transcript correction | FR-01.4 is not implemented. |
| Dev loop | `dev.ps1` stops every service when `langgraph dev` hot-reloads; restart the reloaded service instead. |
