# Architecture review: interactive voice tutor

Status: review of the code at commit `751abfd`, compared with
[SPEC.md](./SPEC.md) and [TECH_STACK_SPEC.md](./TECH_STACK_SPEC.md). It has been updated for
the streaming latency pass. Sections 1–2 describe the current code, the **Status** column in §2.2
tracks each latency issue, and §6 records the measured results.

Review priorities:

1. **Latency** from the end of student speech to the first tutor audio.
2. **No hardcoded exercises or subjects.** Activities should be data, not code.
3. **Reuse existing frontend canvas and interactivity components**, and connect
   them to the agent through a flexible contract instead of one tool per subject.

---

## 1. Summary of what is built

### 1.1 Runtime topology

```mermaid
flowchart LR
  subgraph Browser
    Mic[MicCapture<br/>AudioWorklet → 16 kHz PCM16]
    Player[PcmPlayer<br/>24 kHz PCM16]
    UI[React + shadcn<br/>TutorPanel + CanvasWorkspace]
    Py[Pyodide worker<br/>runs student Python]
  end
  subgraph "Voice gateway (FastAPI :8000)"
    WS[VoiceSession<br/>/ws/voice]
    STT[Azure Speech STT<br/>continuous recognition]
    TTS[Azure Speech TTS<br/>MAI-Voice-2, 2 pre-connected synthesizers,<br/>streamed PCM chunks]
  end
  subgraph "Agent Server (langgraph dev :2024)"
    G[create_agent graph<br/>9 canvas tools, static system prompt,<br/>canvas state as last message]
  end
  LLM[(Azure OpenAI<br/>Responses API, reasoning model)]

  Mic -- binary 20 ms PCM frames --> WS
  WS --> STT
  STT -- partial / final --> WS
  WS -- runs.stream SSE --> G
  G <--> LLM
  G -- messages + custom canvas events --> WS
  WS --> TTS
  WS -- JSON: text, canvas.*<br/>binary: turn_id + PCM16 --> UI
  UI --> Player
  UI <--> Py
  UI -- canvas.update / canvas.submit --> WS
```

Three processes are started by [dev.ps1](./dev.ps1): the LangGraph Agent Server, the FastAPI voice
gateway and the Vite frontend.

### 1.2 Backend

| Area | Implementation |
| --- | --- |
| Agent | [graph.py](./backend/src/agent/graph.py): a single `create_agent` ReAct loop on a reasoning deployment via the Responses API, using the default reasoning effort. The system prompt is static so it can be cached. `CanvasStateMiddleware` appends a text rendering of the whole canvas as the final `<canvas_state>` message on every model call, and that message is not saved in history. The prompt asks the model to speak one sentence before calling any tool. It also contains a hand-written “subject playbook” for maths, physics, chemistry, biology and computing. |
| Canvas tools | [canvas.py](./backend/src/agent/canvas.py): `open_working`, `open_code`, `plot_graph`, `draw_free_body_diagram`, `draw_labelled_diagram`, `create_table`, `ask_questions`, `mark_work`, `close_canvas`. Each validates a Pydantic spec, stores an item in `TutorState.canvas`, and streams a `canvas.upsert` custom event without the `answer_key`. |
| Scene builders | [scenes.py](./backend/src/agent/scenes.py): deterministic SVG-element builders for function graphs (with a safe AST expression evaluator) and free-body diagrams on a 100 × 70 view box. |
| Student evidence | Student work comes back as structured JSON (`lines`, `code`/`stdout`/`tests`, `labels`, `cells`, `answers`) in `canvas_responses`. `describe_canvas` turns it into text, including the expected answers, for the model. |
| Voice gateway | [session.py](./backend/src/voice/session.py): one WebSocket per session. STT partials trigger barge-in, and STT finals start a turn. Each turn runs three concurrent stages: (1) a producer reads the agent stream, sends canvas events immediately and starts a synthesis task for each sentence; (2) synthesis tasks take one of two pre-connected synthesizers in FIFO order, so sentence N+1 is synthesized while N plays; (3) a sender sends `tutor.text` and then streams that sentence’s audio as binary frames, in order. Cancelling a turn stops the synthesizers and waits for their worker threads to finish. |
| STT / TTS | [stt.py](./backend/src/voice/stt.py) uses a push stream and continuous recognition. [tts.py](./backend/src/voice/tts.py) uses `start_speaking_text_async` and `AudioDataStream` to forward 100 ms PCM chunks as they arrive. It forwards only whole samples, and `connect()` opens the service connection ahead of time. |
| Agent client | [agent_client.py](./backend/src/voice/agent_client.py) uses `langgraph_sdk` `runs.stream` with `messages-tuple` + `custom` modes and `multitask_strategy="interrupt"`. It splits sentences as text streams in, and flushes buffered text when a tool call or a new model call starts. |

### 1.3 Frontend

| Area | Implementation |
| --- | --- |
| Session | [useTutorSession.ts](./frontend/src/hooks/useTutorSession.ts): reducer state, WebSocket protocol (`binaryType = "arraybuffer"`), 300 ms debounced `canvas.update`, turn cancellation via `cancelledTurns`. |
| Protocol | [protocol.ts](./frontend/src/lib/protocol.ts) mirrors `session.py` manually and uses a closed `CanvasItem` union of five kinds. `parseAudioFrame` decodes binary audio frames, which contain a `uint32` little-endian turn id followed by PCM16. |
| Canvas | [CanvasWorkspace.tsx](./frontend/src/components/canvas/CanvasWorkspace.tsx) uses tabs and a `switch` over `item.kind` to render `WorkingCanvas`, `CodeCanvas` (CodeMirror + Pyodide), `DiagramCanvas` (hand-rolled SVG with input slots), `TableCanvas` and `QuestionsCanvas`. Marks are shown by `MarkIndicator`. |
| Audio | [audio.ts](./frontend/src/lib/audio.ts): AudioWorklet capture that sends 20 ms frames, with downsampling on the main thread, plus gapless scheduled playback of streamed PCM chunks. |

### 1.4 Strengths worth keeping

- **Typed-spec canvas instead of LLM-generated UI code.** This matches FR-02.5 and keeps rendering
  safe.
- **Structured student evidence instead of screenshots.** It is cheap, precise and easy to mark.
- **Answer keys stay on the server.** `public_item` removes them before anything reaches the
  browser.
- **The voice path is pipelined.** It overlaps agent tokens, synthesis that runs one sentence ahead,
  and streamed binary audio. Barge-in works, and the Agent Server cancels old runs with
  `multitask_strategy="interrupt"`.
- **Code runs in the browser in an isolated Pyodide worker.** There is no server-side code execution.
- The safe expression compiler and the scene builders have tests in
  [test_canvas.py](./backend/tests/unit_tests/test_canvas.py).

### 1.5 Gaps compared with the spec

| Spec item | Current state |
| --- | --- |
| Lesson flow: objective, stages, hint level and transfer problem (SPEC §6–7, FR-05.1) | Not modelled. There is no lesson state, hint ladder or progress, so behaviour depends only on the prompt. |
| Deterministic correctness (FR-04.1/04.2) | Not implemented. The **LLM writes the answer key and marks against it**. Nothing checks algebraic equivalence. |
| Telemetry and latency budgets (TECH §11.4, SPEC §9) | Not implemented in the app. §6 uses one-off measurements from a scripted WebSocket client. |
| Reconnect and resume (FR-05.2) | Not implemented. A new socket creates a new thread. |
| Transcript correction (FR-01.4) | Not implemented. |
| Configuration | The speech endpoint, region and voice are hardcoded in [config.py](./backend/src/voice/config.py). Speech reuses `AZURE_OPENAI_API_KEY`. |

---

## 2. Latency analysis

### 2.1 Critical path for one spoken turn

Original code:

```text
student stops speaking
 └─ STT end-of-utterance silence timeout ............ ~0.5–1.0 s (SDK default segmentation)
    └─ final transcript → gateway → Agent Server (HTTP + thread checkpoint load)
       └─ reasoning model TTFT (reasoning tokens before any text) ... often 1–3 s+
          └─ [if the model calls a canvas tool first]
             tool call → checkpoint write → 2nd model call → TTFT again
             └─ first sentence complete (regex needs the whitespace AFTER "." —
                waits for the next token or end of stream)
                └─ TTS synthesizes the WHOLE sentence before returning (not streamed)
                   └─ base64 JSON over WebSocket → decode → schedule playback
```

After the streaming pass, with measured values:

```text
student stops speaking
 └─ STT end-of-utterance silence timeout ............ ~0.5–1.0 s (unchanged, L9)
    └─ gateway → Agent Server run start ............. ~0.5 s overhead vs in-process (L8)
       └─ model first text token ..................... ~0.5–1.0 s (default reasoning)
          └─ first sentence complete; spoken before any tool call runs
             └─ MAI first audio chunk (pre-connected) .. ~0.8 s fixed, then streamed
                └─ binary frame → schedule playback (sentence N+1 already synthesizing)
```

In the original code, each stage waited for the previous one. Now the remaining cost is mostly
fixed service latency. The issues are listed below, from largest to smallest.

### 2.2 Specific issues

| # | Issue (original code) | Where | Effect | Status |
| --- | --- | --- | --- | --- |
| L1 | **The reasoning model is used for every conversational turn.** `include=["reasoning.encrypted_content"]` with no effort setting means hidden reasoning tokens are generated before speech starts. | `graph.py` | Measured time to first text was ~0.5–1.0 s at the default setting | **Open.** Same model kept, as requested. `effort="low"` is an option on the same deployment, but `minimal` is unsupported |
| L2 | **The prompt tells the model to use tools before speaking** (“use the canvas tools… then talk about it”). A tool-first turn needs at least two model calls before the first spoken word. | `graph.py` `BASE_PROMPT` | Doubles TTFT on canvas turns | **Done.** The model now speaks first, and that text is released when the tool call starts |
| L3 | **The LLM generates diagram coordinates.** `draw_labelled_diagram` asks the model for many `Shape` objects with x/y values. This produces hundreds of output tokens, gives inconsistent visual quality, and makes the student wait for all of them. | `canvas.py` | Seconds on diagram turns | **Open.** See §4.3 asset-based diagrams |
| L4 | **TTS is not streamed.** `speak_text_async().get()` returns only after the whole sentence has been synthesized. | `tts.py` | Adds roughly the full synthesis time of sentence 1 | **Done.** `AudioDataStream` sends 100 ms chunks |
| L5 | **LLM streaming and TTS run serially.** `_tutor_turn` awaits TTS inside the `async for` loop, so it stops consuming agent tokens while it synthesizes. Each sentence adds the TTS round trip. | `session.py` | Gaps between sentences | **Done.** Concurrent stages with one-sentence lookahead |
| L6 | **A synthesizer is created for each turn.** Its connection is not pre-opened, so the first sentence also pays for TLS/WebSocket setup. | `session.py` | Measured cold start at +0.35 s | **Done.** Two pre-connected synthesizers per session |
| L7 | **The canvas is in the system prompt.** `describe_canvas` output is appended to the system message, so it changes whenever the canvas changes. This invalidates the provider prompt-prefix cache for the whole conversation history. | `graph.py` `tutor_prompt` | Higher TTFT as conversations grow | **Done.** Static system prompt with a trailing `<canvas_state>` message. The whole canvas is still sent each call |
| L8 | **There is an extra network hop and persistence work.** The flow is gateway → Agent Server over HTTP/SSE, with checkpoint reads and writes at each step, before the gateway reaches Azure OpenAI. | `agent_client.py` | Measured ~0.5 s per turn | **Open.** See §4.5.5 |
| L9 | **STT endpointing is not tuned.** It uses the default segmentation silence and does not start any work speculatively from stable partials. | `stt.py` | 0.3–0.8 s | **Open** |
| L10 | **Audio uses base64 JSON** (+33% size, plus JSON parsing). The mic worklet also sends every 128-sample quantum, about 375 tiny WebSocket frames per second, and downsamples on the main thread. | `session.py`, `audio.ts` | Small but continuous | **Done.** Binary frames and 20 ms mic frames. Downsampling still runs on the main thread |
| L11 | **Sentence splitting waits for the next token.** `(?<=[.!?])\s+` cannot emit a sentence until whitespace arrives after it. Text before a tool call and text after it were also joined (`"five?What"`), which caused missed breaks and multi-second MAI silences. | `agent_client.py` | One token per sentence, and seconds when text is joined | **Mostly done.** Text is flushed on a tool call or a new model call. Mid-message sentences still wait one token |
| L12 | **There is no latency instrumentation.** Without it, the latency budget cannot be managed. | — | — | **Open.** §6 used a one-off WebSocket probe |

### 2.3 Correctness issues on the voice path

- **Barge-in is too sensitive.** Any non-empty `recognizing` partial cancels the tutor. This
  includes coughs, “mm”, and tutor audio that leaks through echo cancellation. Require a minimum
  speech duration or word count, or use semantic VAD, before cancelling.
- **The agent history can include speech the student never heard.** After a barge-in, the Agent
  Server run may already have written the full AI message, or may continue running until it is
  interrupted. The model then believes it said things the student did not hear. Truncate the stored
  AI message to the sentences that were played, for example by sending
  `tutor.played{turn_id, sentence_index}` from the client and updating state.
- ~~`Synthesizer.stop()` does not stop the blocking `.get()` running in `asyncio.to_thread`, so a
  cancelled turn can keep a worker thread busy.~~ **Fixed:** cancelling a turn calls
  `stop_speaking_async().get()`, which ends the `AudioDataStream` read loop, and waits for the
  worker thread before the synthesizer is reused.

---

## 3. Hardcoding analysis

Exercises are not stored in the repository. The LLM creates them during the session from tool
arguments. However, **subjects, widget types and pedagogy are all compiled into code**, and every new
interaction requires changes in both languages:

| Hardcoded concept | Locations that must change together |
| --- | --- |
| Subject list | `Subject` literal in `canvas.py`, `Subject` type in `protocol.ts`, subject defaults on each tool (`create_table` → chemistry, `draw_labelled_diagram` → biology, `plot_graph` → maths) |
| Subject pedagogy | `BASE_PROMPT` “Subject playbooks” in `graph.py` |
| Widget kinds | Tool functions in `canvas.py`, the `if/elif` chain in `describe_canvas`, the `CanvasItem` union and `CanvasResponse` union in `protocol.ts`, `switch` plus `KIND_ICONS` plus `DESCRIPTIONS` in `CanvasWorkspace.tsx`, and `Mark.target` grammar in two places |
| Subject-specific visuals | `build_free_body_scene` and `build_graph_scene` in Python, rendered by a custom SVG renderer |
| Starter ideas | `EmptyCanvas` in `CanvasWorkspace.tsx` |
| Speech configuration | Endpoint, voice and language constants in `config.py` |

Adding a chemistry molecule editor today means writing a Python tool, a Pydantic schema, a
`describe_canvas` branch, a TypeScript type, a renderer, a response shape and prompt text. The
widget set, subject list and prompt also grow together in the same files, which increases prompt
size and therefore latency (see L7).

The other major issue is **correctness**. Activities are generated by the model and marked against
answer keys written by the same model. This contradicts FR-04.2.

---

## 4. Recommended architecture

### 4.1 Target shape

```mermaid
flowchart LR
  subgraph Browser
    Reg[Widget renderers<br/>registered by contract name]
    Surface[Canvas surface<br/>tldraw / tabs host]
    W1[MathLive / Compute Engine]
    W2[JSXGraph or Mafs / GeoGebra]
    W3[CodeMirror + Pyodide]
    W4[Generic: table, quiz, labelled image]
    Audio[Audio worklets<br/>capture + playback]
  end
  subgraph "Realtime gateway (single process)"
    VAD[STT + semantic VAD / endpointing]
    Talker[Fast talker LLM<br/>streams speech immediately]
    TTS[Streaming TTS<br/>text-stream in, PCM chunks out]
    Thinker[Tutor graph — LangGraph<br/>plans, calls widget tools, checks]
  end
  subgraph Content
    Bank[(Activity bank<br/>JSON/YAML, versioned)]
    Packs[(Subject/skill packs<br/>prompt fragments, rubrics)]
    Check[Deterministic checkers<br/>sympy, units, tests, exact/set match]
  end

  Contracts[(Shared widget contracts<br/>JSON Schema, versioned)]
  Contracts -. build-time types .-> Reg
  Contracts -. loaded at startup .-> Thinker
  Thinker -- show_widget(type, props) --> Surface
  Surface --> Reg
  Surface --> W1 & W2 & W3 & W4
  W1 & W2 & W3 & W4 -- typed events / responses --> Thinker
  Thinker <--> Bank & Packs & Check
  Thinker -- brief, intent --> Talker
  Talker --> TTS --> Audio
  Audio --> VAD --> Talker
```

### 4.2 A shared widget contract (subject-agnostic), with subject logic on the backend

Widgets are **interaction primitives**: step-by-step maths input, interactive graph, code editor,
labelled image, quiz and table. They know **how to render and collect input**, but they do not know
**what** to teach, the correct answer, or how to mark it. Subject knowledge stays in backend content
and checkers (§4.4):

| Concern | Lives in | Example |
| --- | --- | --- |
| Widget contract: name, description, `props` schema and `response` schema | Shared `contracts/widgets/*.json` package, versioned and read by both sides | `math.steps` accepts `{prompt, start?}` and returns `{lines: [{latex, mathjson}]}` |
| Rendering and input capture | Frontend component registered under that contract name | `MathStepsWidget` built on MathLive |
| Instant local feedback (optional, never authoritative) | Frontend | Compute Engine highlights a line as “not equivalent” while the student types |
| Subjects, topics, pedagogy and allowed widgets per topic | Backend subject/skill packs | The linear-equations pack allows `math.steps`, `graph.interactive` and `quiz` |
| Exercises, answer keys and hints | Backend activity bank | `3x + 5 = 20`, solution `x = 5`, misconception list |
| Marking and verdicts | Backend checkers | sympy equivalence on each submitted line |
| Text description of the canvas for the model | Backend, using a per-widget summariser keyed by contract name | `line-2: 3x = 15 (equivalent to line-1)` |

Adding a new subject should mean adding content and possibly a checker, with no frontend change.
Adding a new kind of interaction means adding one contract, one component and, optionally, one
summariser. It should not require editing subject code or a `switch` statement.

```text
contracts/widgets/math.steps.json        ← JSON Schema: description, props, response
frontend/src/widgets/math-steps.tsx      ← registerWidget("math.steps", MathStepsWidget)
backend/src/agent/widgets/math_steps.py  ← summarize(props, response) -> str  (optional)
content/maths/linear-equations.yaml      ← activities reference widget "math.steps"
```

- The backend loads the contracts **when it starts**. It does not take a manifest from the browser
  at runtime, because a client-supplied description would be prompt-injection surface and the
  backend would depend on the client for its tool definitions. The client only sends the contract
  **version** it supports in `session.ready`, and the backend refuses to start the session if they
  do not match.
- The backend provides one generic tool, `show_widget(widget, props, item_id?)`, plus
  `mark_work`, `focus` and `close`. It can also create one typed tool per contract when the session
  starts if stronger argument validation helps the model. `props` is validated against the contract
  before `canvas.upsert` is streamed.
- In most turns the agent should **reference an activity** (`show_activity(activity_id)`) and let
  the backend expand it into widget props plus a server-only answer key. Free-form `show_widget`
  calls are for improvised cases and must still pass a checker before marking.
- Canvas state becomes `{id, widget, props, response, feedback}`. `describe_canvas` uses the
  backend summariser for the widget, or compact JSON if there isn’t one. The `if/elif` chain is
  removed. Responses from the client are validated against the `response` schema and never
  trusted for correctness.
- `protocol.ts` types and Pydantic models are generated from the same JSON Schema files, for
  example with `json-schema-to-typescript` and `datamodel-code-generator`, so the two sides cannot
  drift.
- **The prompt should include only widgets relevant to the current lesson.** The active subject pack
  limits which contracts are exposed. This keeps the tool list and prompt short, which reduces
  latency.

This is the same pattern used by agent UI protocols such as **AG-UI / CopilotKit** frontend tools
(`useFrontendTool`/`useCopilotAction`) with LangGraph, and by declarative agent-UI specifications such
as **A2UI** or **MCP Apps**. Adopting AG-UI would replace most of the custom WebSocket event
vocabulary for canvas and state sync, while keeping the custom audio channel. Run a small spike
before committing to it. Even without the dependency, the registry pattern provides most of the
benefit.

### 4.3 Reuse existing interactive components

Replace hand-rolled renderers with mature libraries that expose **state APIs the agent can read and
write**:

| Need | Suggested component | Why |
| --- | --- | --- |
| Shared freeform surface for pointing, ink, highlights and arranging widgets | **tldraw** (custom shapes host widgets; it also has an agent starter template) or **Excalidraw** | Supports “tutor highlights this term”, student sketching, and a spatial canvas instead of tabs. Both have programmatic shape APIs and serialisable state. |
| Maths input | **MathLive** `<math-field>` | Gives proper maths entry on touch and keyboard, and outputs LaTeX and **MathJSON**. It replaces free-text lines in `WorkingCanvas`. |
| Maths checking in the browser | **CortexJS Compute Engine** | Provides equivalence and simplification on MathJSON, so steps can be checked instantly without a round trip. |
| Graphs and geometry | **JSXGraph**, **Mafs** (React) or the **GeoGebra Apps API** | Supports draggable points, sliders and constructions. The agent can specify the board declaratively, and the student’s moves are readable state. |
| Diagrams (biology, apparatus) | Curated **SVG/image assets with hotspot slots** | The model chooses an asset id and labels instead of generating coordinates. This fixes L3 and improves visual quality. |
| Flow and structure diagrams | **Mermaid** (or mermaid-to-excalidraw) | Compact text input means fewer tokens. |
| Chemistry | **Ketcher** / **RDKit.js**, **3Dmol.js** | Supports structure drawing, SMILES checks and 3D viewing. |
| Simulations | **PhET HTML5** embeds, **Matter.js** | Provides ready-made physics and chemistry interactives. Check the licence for each one. |
| Code | Keep **CodeMirror + Pyodide** | It already works well. Preload Pyodide when the session starts so the first run is faster. |

The existing `free_body` and `graph` scene builders can become **presets** of the generic graph or
diagram widget instead of separate tools.

### 4.4 Separate exercises, subjects and checking from code

1. **Activity bank as data.** Store versioned activity files such as
   `content/maths/linear-equations/*.yaml`, each containing `{objective, widget, props, solution,
   checker, hints[ladder], misconceptions[]}`, and validate them against the widget registry in
   CI. Add an `find_activity(topic, level, objective)` tool, and keep `generate_activity` as a
   fallback whose output must pass the same checker before it is shown.
2. **Subject and skill packs.** Move the “subject playbooks” out of `BASE_PROMPT` into small packs
   that are loaded for the active topic only. Each pack contains prompt fragments, allowed widgets
   and rubrics. This makes the static prompt shorter and stable, which helps caching.
3. **Deterministic checkers registry.** Use `checker: algebra_equivalent | numeric_tolerance |
   units | set_match | python_tests | exact`. Backend checkers can use sympy or pint, and frontend
   checkers can use Compute Engine. The agent receives **verdicts** (“line-3: not equivalent to
   line-2; sign error likely”) instead of `expected` vs `student` strings. This satisfies FR-04 and
   reduces the model’s reasoning work.
4. **Lesson state in the graph.** Add `objective`, `stage`, `hint_level`, `misconceptions` and
   `evidence[]` to `TutorState`, with a small policy node that chooses the next move (elicit,
   probe, scaffold or verify). This puts the spec’s teaching loop in code instead of relying only on
   the prompt.

### 4.5 Latency architecture changes

Ordered by expected improvement relative to effort. Items 3, 4 and 7, plus the speak-first part
of item 2, were done in the streaming pass (§6). The remaining items are still open.

1. **Instrument first.** Record per-turn timestamps for `speech_end`, `stt_final`,
   `llm_first_token`, `first_sentence`, `tts_first_byte`, `client_play_start` and
   `tool_calls[n]`. Log them with the turn id, and add OpenTelemetry spans as described in
   TECH_STACK_SPEC §3.
2. **Use a fast talker model and an asynchronous thinker model (deferred, because the same model
   is kept for now).** Use a fast non-reasoning or low-reasoning deployment for the spoken reply,
   or set `reasoning={"effort": "low"}` on the current deployment, which does not support
   `minimal` (L1). Run canvas and tool work in parallel instead of before speech: the talker can say
   “Let’s look at the forces on this block” while the widget tool call runs. ✅ The prompt now
   asks the model to **speak first, then call tools** (L2).
3. ✅ **Stream TTS end to end (L4–L6).**
   - ✅ Two `SpeechSynthesizer`s per session, pre-opened with
     `speechsdk.Connection.from_speech_synthesizer(s).open(True)` and reopened at the start of
     each turn.
   - ✅ `start_speaking_text_async` and `AudioDataStream` forward audio chunks as they arrive.
   - ❌ **Text-stream input** (`SpeechSynthesisRequestInputType.TextStream`) was tested and
     rejected: with MAI-Voice-2 it reached first audio more slowly (1.3–1.8 s) than sentence
     requests (~0.8 s). Retest it if the voice changes.
   - ✅ Stages are decoupled with `asyncio.Queue`s: agent tokens to per-sentence synthesis tasks to
     an ordered sender. No stage blocks another.
   - Possible next step: try the Flash voice recommended in TECH_STACK_SPEC §4.2 for interactive
     turns and compare its fixed time to first audio.
4. ✅ **Keep the system prompt stable for caching (L7).** The system prompt is fixed and the
   canvas summary is sent as the **latest** message. Still open: send only changed items, not the
   whole canvas every call.
5. **Remove the extra hop (L8, measured at ~0.5 s per turn).** Run the compiled graph in the gateway process with
   `graph.astream(...)` and an async Postgres or SQLite checkpointer, or move the WebSocket into the
   Agent Server through its custom-app mechanism (`http.app` in `langgraph.json`). Use a single
   process for the realtime path.
6. **Improve endpointing and barge-in (L9).** Set
   `Speech_SegmentationSilenceTimeoutMs` (about 300–500 ms), or use semantic end-of-turn
   detection. Optionally start the LLM speculatively on a stable partial and discard the result if
   the final transcript differs. Only barge in after about 300 ms of sustained speech or more than
   one word.
7. ✅ **Optimise transport (L10).** Audio is sent as **binary** WebSocket frames with a
   `uint32` turn-id header, and mic audio is batched into 20 ms frames in the worklet. Still open:
   resample in the worklet instead of on the main thread.
8. **Co-locate services.** Put Speech, OpenAI and the gateway in one region, and make the endpoint
   and region configurable (`config.py`).
9. **Evaluate speech-to-speech (TECH_STACK_SPEC §4.3).** Spike **Azure OpenAI Realtime
   (`gpt-realtime`)** with function calling, or **Azure AI Voice Live**, which includes server VAD,
   noise suppression and echo cancellation. Use the same widget tools in the test. It may remove
   STT/TTS hops entirely; the trade-off is weaker per-turn pedagogical control and fewer voice
   choices. The talker and thinker split from item 2 fits this model naturally, with the realtime
   model as the talker and LangGraph as the thinker.

### 4.6 Smaller fixes

- Truncate the stored AI message on barge-in to the sentences that were played (§2.3).
- Add a `session.resume{thread_id}` path for FR-05.2.
- Use a separate `AZURE_SPEECH_KEY`. Do not reuse the OpenAI key.
- Return tool errors from `draw_free_body_diagram` and `mark_work` consistently. `plot_graph`
  catches errors, while `draw_free_body_diagram` does not.

---

## 5. Suggested sequencing

| Phase | Scope | Outcome |
| --- | --- | --- |
| 0 — Measure (½ day) | Turn timing telemetry in the app (§4.5.1) | Ongoing p50/p90 time to first audio. §6 has a one-off baseline |
| 1 — Quick latency wins | ✅ **Done (§6):** speak-before-tools prompt, pre-connected streaming synthesizers, queue-decoupled pipeline, canvas out of the system prompt, binary audio, 20 ms mic frames. **Remaining:** reasoning effort, in-process graph (~0.5 s), STT endpoint timeout | Canvas-turn first audio went from 5.6–7.3 s to 2.7–5.5 s |
| 2 — Widget contracts (3–5 days) | Shared JSON Schema contracts, generic `show_widget`, generated TS/Pydantic types, backend summarisers, per-lesson filtering; port the five existing widgets | Add interaction types without touching subject code, and add subjects without touching the frontend |
| 3 — Content and checking (1 week) | Activity bank schema, `find_activity`, checkers (sympy + Compute Engine), lesson state and hint ladder for the MVP linear-equations lesson | Meets FR-04 and SPEC §7 |
| 4 — Richer components | MathLive steps, JSXGraph/Mafs graphs, asset-based diagrams, optional tldraw surface | Better interactivity and fewer LLM tokens per visual |
| 5 — Streaming spike | Single-process gateway, `gpt-realtime` / Voice Live. Text-stream TTS was already tested and rejected for MAI-Voice-2 (§6) | Decision recorded against the latency budget |

---

## 6. Implemented: streaming latency pass

This pass did not change the model. Measurements use typed turns against the live services and
compare the time from `user.text` to the first audio byte.

| Change | Fixes |
| --- | --- |
| TTS streams PCM chunks with `start_speaking_text_async` and `AudioDataStream` instead of waiting for the whole sentence | L4 |
| Agent tokens, TTS and socket sending run as separate concurrent stages. Two pre-connected synthesizers synthesize sentence N+1 while sentence N plays, and audio is still sent in order | L5, L6 |
| Synthesizer connections open at session start and reopen at the start of each turn, while the model is thinking | L6 (cold start measured at +0.35 s) |
| Spoken text is released as soon as the model starts a tool call, and separate model calls are never joined into one sentence. Joining them caused missed sentence breaks and multi-second silences in MAI output | L2, L11 (partly) |
| The prompt asks for one spoken sentence before any tool call | L2 |
| The system prompt is static and the canvas state is appended as the final `<canvas_state>` message | L7 |
| Audio uses binary WebSocket frames (`uint32 turn_id` + PCM16), and the mic sends 20 ms frames instead of 128-sample quanta | L10 |

| Turn | Before: first audio | After: first audio |
| --- | --- | --- |
| “Help me solve 3x + 5 = 20” (canvas turn) | 5.6–5.9 s | 2.7–3.1 s |
| Follow-up answer (no canvas) | 3.5–3.8 s | 3.1–3.7 s |
| “Forces on a box on a slope” (diagram turn) | 7.1–7.3 s | 5.3–5.5 s |
| First text to first audio | 1.3–2.0 s | ~0.8 s (MAI’s fixed time to first audio) |

Measurements and remaining options:

- MAI-Voice-2 has a fixed time to first audio of about 0.8 s regardless of sentence length.
  Streaming text input to TTS (`TextStream`) was slower with this voice (1.3–1.8 s), so the
  pipeline keeps sentence-level requests.
- Agent Server overhead before the first event is about 0.5 s compared with running the graph
  in-process (§4.5.5).
- With default reasoning, the model reaches its first text token in about 0.5–1.0 s. Setting
  `reasoning.effort` to `low` gave about 0.5 s on the second request. `minimal` is not supported
  by this deployment.
- Diagram turns are still slow because the model writes coordinates (L3). Asset-based diagrams
  (§4.3) address this.
