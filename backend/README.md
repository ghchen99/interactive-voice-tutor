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
6. If the student starts speaking (or sends another turn) while the tutor is
   replying, the gateway cancels the turn and sends `tutor.interrupted`.

The WebSocket message protocol is documented in `src/voice/session.py`.

## Canvas

The agent shares a canvas with the student through deterministic tools in
`src/agent/canvas.py`; it never generates UI code or reads screenshots.

| Tool | Canvas | Subjects |
| --- | --- | --- |
| `open_working` | Step-by-step working, one line per step | Maths, physics, chemistry |
| `open_code` | Python editor, terminal and tests (runs in the browser via Pyodide) | Computing |
| `plot_graph` | Axes, sampled function curves and points | Maths |
| `draw_free_body_diagram` | Body, incline and force arrows | Mechanics |
| `draw_labelled_diagram` | Simple shapes with label slots | Biology, science apparatus |
| `create_table` | Results table with blank cells | Science practicals |
| `ask_questions` | Multiple-choice and short-answer questions | Any |
| `mark_work` | Ticks, crosses, hints and comments on parts of an item | Any |
| `close_canvas` | Removes an item | Any |

1. A tool validates its typed arguments, builds the item (diagrams become SVG
   primitives on a 100 × 70 view box in `src/agent/scenes.py`) and stores it in
   agent state. Answer keys stay in state and are never sent to the browser.
2. The tool streams a public copy as a `canvas.*` custom event, which the gateway
   forwards to the browser.
3. The student answers with structured data: working lines, code with run output
   and test results, label text, table cells and answers. The browser sends
   `canvas.update` messages, and the gateway passes them to the agent as
   `canvas_responses` on the next turn.
4. A dynamic prompt renders the canvas, answer keys and student responses as text
   for the model on every call, so it can mark specific parts with `mark_work`.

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
