# Backend

The backend has two processes:

| Process | Command | Port | Purpose |
| --- | --- | --- | --- |
| Agent Server | `langgraph dev` | 2024 | Runs the LangGraph tutor agent (`src/agent`) |
| Voice gateway | `uvicorn voice.app:app --port 8000` | 8000 | Browser mic → speech-to-text → agent → MAI-Voice-2 → browser audio (`src/voice`) |

## Setup

```powershell
cd backend
uv sync
Copy-Item .env.example .env   # then fill in the Azure OpenAI values
```

## Run

In two terminals from `backend` with the venv activated (`.\.venv\Scripts\Activate.ps1`):

```powershell
langgraph dev --no-browser
```

```powershell
uvicorn voice.app:app --port 8000
```

Start the frontend (see `../frontend/README.md`) and open <http://localhost:5173>.
Use headphones so the tutor's voice isn't picked up by the microphone and treated
as an interruption.

## Voice flow

1. The browser captures the microphone, downsamples it to 16 kHz mono PCM16 and
   streams it over `ws://localhost:8000/ws/voice`.
2. The gateway pushes the audio into Azure Speech continuous recognition and
   returns partial and final transcripts.
3. Each final transcript becomes a student turn on a per-session Agent Server
   thread, so the tutor keeps conversation context.
4. The agent reply streams back token by token and is split into sentences.
5. Each sentence is synthesised with `en-US-Harper:MAI-Voice-2` as 24 kHz PCM16
   and streamed to the browser, so playback starts before the full reply is ready.
6. If the student starts speaking while the tutor is audible, the gateway sends
   `tutor.pause` on the first partial transcript. It confirms the barge-in after
   ~300 ms of continued speech, a 2+ word partial or a non-empty final, then cancels
   the turn and sends `tutor.interrupted`; otherwise it sends `tutor.resume` within
   ~800 ms. The next turn tells the agent which sentences the student actually heard,
   so it acknowledges the interruption instead of repeating itself.

The WebSocket message protocol is documented in `src/voice/session.py`.

## Canvas

The agent shares a canvas with the student. It never generates UI code or reads
screenshots: it calls typed `show_<widget>` tools generated from the widget
registry in `src/agent/widgets/`. Widgets are interaction primitives, not
subjects, so the same `timeline` serves Chinese dynasties and the history of jazz.

| Widget (tool `show_<name>`) | What the student does | Checked by |
| --- | --- | --- |
| `card` | Reads a short explainer with key points | — |
| `working` | Writes one step per line | sympy equivalence when `equation` is set |
| `free_response` | Answers an open question | The model, against a hidden rubric |
| `questions` | Multiple-choice or typed answers | exact / numeric / algebra / open per question |
| `table` | Fills blank cells | exact or numeric when answers are given |
| `order` | Drags items into order | Position match |
| `categorise` | Puts items into groups | Exact match |
| `match` | Pairs left items with right items | Exact match |
| `timeline` | Explores a scaled timeline, or orders events with dates hidden | Position match in order mode |
| `concept_map` | Fills hidden node or edge labels in an auto-laid-out graph | Exact match, with a spelling allowance |
| `chart` | Reads a line, bar, scatter or area chart (compiled to Vega-Lite here) | — |
| `diagram` | Fills label slots on a preset: `function_graph`, `free_body`, `neural_network`, `shapes` (last resort) | Exact match |
| `code` (coding pack) | Edits and runs Python in the browser with tests | Test results |

Plus `mark_work` (automatic verdicts become ticks and crosses; the model adds
hints and comments), `close_canvas` and `load_packs`.

1. A tool validates its typed arguments, then the widget checks they make sense
   (answers among the options, edges pointing at real nodes, slots that do not
   overlap). On failure the model gets the error and one retry; a second failure
   shows the same content as a plain card so the lesson continues.
2. The widget builds public props plus a server-only answer key and description,
   and streams the props as a `canvas.upsert` custom event, which the gateway
   forwards to the browser.
3. The student answers with structured data. The browser sends `canvas.update`
   messages, and the gateway passes them to the agent as `canvas_responses`.
4. Middleware appends a `<canvas_state>` message on every model call: each item,
   the student's work, deterministic checker verdicts (`src/agent/checkers.py`),
   and lesson notes that nudge towards unused representations and fresh scenarios
   (`src/agent/variety.py`).

**Domain packs** (`src/agent/packs.py`) are optional guidance and tools for a
domain such as maths, history, music, machine learning or markets. Any topic works
without one; tools in a pack (the code editor) are hidden until it is loaded.

**Contracts.** The props and response models are exported as JSON Schema and the
frontend types are generated from it, so the two sides cannot drift. After
changing a widget's props or response:

```powershell
uv run python scripts\export_contracts.py   # writes ../contracts/widgets.schema.json
cd ..\frontend; npm run contracts           # regenerates src/lib/widgets.gen.ts
```

A unit test fails if the committed schema is out of date, and the frontend build
fails if a widget has no renderer.

The speech endpoint and voice are set in `src/voice/config.py`.

## Speech SDK examples

`examples/speech/` has standalone scripts showing the Azure Speech SDK
configuration the gateway builds on. The gateway doesn't use them. They read
`AZURE_OPENAI_API_KEY` from `backend/.env` and use your default microphone or speaker.

| Script | Shows |
| --- | --- |
| `stt/azure-speech-to-text.py` | Continuous speech-to-text from the microphone |
| `tts/mai-voice-2.py` | MAI-Voice-2 text-to-speech (other MAI voices listed in comments) |
| `tts/azure-text-to-speech.py` | Azure HD neural voice text-to-speech (other voices listed in comments) |

```powershell
python examples\speech\tts\mai-voice-2.py
```

## Test

```powershell
pytest tests\unit_tests   # no network
pytest                    # includes a live Azure OpenAI call
python scripts\chat.py    # text chat against a running Agent Server
```
