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

Open <http://localhost:8000> for the development voice client. Use headphones so
the tutor's voice isn't picked up by the microphone and treated as an interruption.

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

The speech endpoint and voice are set in `src/voice/config.py`. The scripts in
`stt/` and `tts/` are standalone demos and are not used by the gateway.

## Test

```powershell
pytest tests\unit_tests   # no network
pytest                    # includes a live Azure OpenAI call
python scripts\chat.py    # text chat against a running Agent Server
```
