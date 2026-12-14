# Architecture

An any-topic voice tutor. The student talks; a LangGraph agent replies by voice and opens
interactive widgets on a shared canvas. Students answer on the canvas with structured data,
never screenshots. Planned work is in [TODO](./TODO).

Design goals:

1. **Low latency** from the end of student speech to the first tutor audio.
2. **Any topic, no hardcoded exercises.** Seals, music theory, coding, Chinese history,
   trading or machine learning all work without new code.
3. **Reuse mature components** for interactivity instead of hand-rolled UI.
4. **Generative but schema-safe.** The agent invents varied scenarios, but everything it sends
   to the UI validates.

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

## 2. Voice path

| Stage | Implementation |
| --- | --- |
| Capture | An AudioWorklet batches 20 ms frames, downsampled to 16 kHz PCM16 and sent as binary WebSocket frames ([audio.ts](./frontend/src/lib/audio.ts)). |
| Recognition | Azure Speech continuous recognition over a push stream ([stt.py](./backend/src/voice/stt.py)). Partials pause playback; ~300 ms of speech, 2+ words or a non-empty final confirm the barge-in, otherwise playback resumes within ~800 ms ([interruptions.py](./backend/src/voice/interruptions.py)). Finals start a turn. |
| Agent | [agent_client.py](./backend/src/voice/agent_client.py) streams `messages-tuple` + `custom` events with `multitask_strategy="interrupt"`, splits sentences as tokens arrive, and flushes text when a tool call or new model call starts. The prompt asks for one spoken sentence before any tool call. |
| Synthesis | Two pre-connected MAI-Voice-2 synthesizers ([tts.py](./backend/src/voice/tts.py)) synthesize sentence N+1 while N plays, streaming 100 ms PCM chunks via `AudioDataStream`. Each chunk is copied out of the SDK's read buffer before the next read. |
| Pipeline | [session.py](./backend/src/voice/session.py) decouples agent tokens, per-sentence synthesis and an ordered sender with `asyncio.Queue`s. Cancelling a turn stops synthesizers and waits for worker threads. It also estimates when each sentence plays in the browser, so a confirmed barge-in prefixes the next turn with an `<interrupted>` note listing what the student heard. |
| Playback | A playback AudioWorklet keeps one continuous sample queue and resamples 24 kHz to the device rate with state carried across chunks, so chunk boundaries are seamless. It reports idle when drained, supports `pause`/`resume` (holding the queue) while a barge-in is confirmed, and `clear` once it is. |
| Prompt caching | The system prompt is static; canvas state, checker verdicts and lesson notes are appended as a trailing `<canvas_state>` message. |

Measured first-audio latency (typed turns against live services): about 2.7–3.1 s for a canvas
turn, 3.1–3.7 s for a plain follow-up and 5.3–5.5 s for a diagram turn. Fixed costs are about
0.8 s for MAI-Voice-2’s time to first audio, about 0.5 s for the Agent Server hop and 0.5–1.0 s
for the model’s first token at default reasoning.

## 3. Canvas and teaching

### 3.1 Widget contracts

Widgets are **interaction primitives organised by representation**, not by subject. Each widget
in [widgets/](./backend/src/agent/widgets/) declares three Pydantic models: `args` (what the
model writes, including answers), `props` (what the browser receives) and `response` (what the
student sends back), plus optional `verdicts` and `summarize`.

- One typed `show_<widget>` tool is generated per widget.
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
`neural_network` and `shapes` (raw coordinates, last resort). With concept maps and presets the
model normally never writes coordinates.

### 3.2 Schema safety

1. **Strict typed arguments.** Pydantic validation, with discriminated unions for presets.
2. **Semantic checks.** For example: answers must be among the options, edges must reference
   real nodes, maths must parse, scene elements must be in bounds, and slots must not overlap.
3. **Repair, then degrade.** The first failure returns a compact error for one retry; a second
   failure shows the same content as a `card`, so the lesson continues.
4. **Validated responses.** Client responses are checked against the response contract before
   they are summarised.
5. **Unknown widgets** render an “unsupported” card in the browser.

### 3.3 Checking

[checkers.py](./backend/src/agent/checkers.py) provides exact matching (with `|` alternatives and
a spelling allowance), numeric tolerance, sympy algebraic equivalence, per-line step equivalence
and order matching. Student maths is restricted to maths characters and known function names, and
parsed with no builtins. `mark_work` applies the verdicts automatically as ticks and crosses, and
the model adds hints and comments. Only “partial” details are shown, so marks never reveal answers.

### 3.4 Prompt, packs and variety

- The system prompt is subject-agnostic and tells the model to choose widgets by representation.
- [packs.py](./backend/src/agent/packs.py) holds optional domain packs (maths, sciences, coding,
  machine learning, history, music, markets, nature, languages). `load_packs` adds guidance to the
  trailing state message and unlocks pack tools (`show_code`). Any topic works without a pack.
- [variety.py](./backend/src/agent/variety.py) records recent activities and adds lesson notes
  suggesting unused representations and a scenario seed.
