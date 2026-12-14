# Interactive voice tutor

A voice AI tutor for any topic. The student talks to the tutor, and the tutor replies by voice
while opening interactive widgets on a shared canvas: explainers, timelines, concept maps,
charts, sorting and matching tasks, quizzes, diagrams and a Python editor. Answers are checked
automatically where possible.

![Voice Tutor lesson workspace](./assets/demo.gif)

## Repository structure

| Path | Contents |
| --- | --- |
| [backend/](./backend/README.md) | LangGraph tutor agent (`src/agent`) and FastAPI voice gateway (`src/voice`) |
| [frontend/](./frontend/README.md) | React voice and canvas client |
| [contracts/](./contracts/widgets.schema.json) | Widget JSON Schema shared by backend and frontend (generated) |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | How the system works |
| [TODO](./TODO) | Planned work |
| [dev.ps1](./dev.ps1) | Starts everything locally |

## Run everything

After filling in `backend/.env` (copy `backend/.env.example`), run from the repo root:

```powershell
.\dev.ps1 -Open
```

This starts the Agent Server (port 2024), the voice gateway (port 8000) and the
frontend (port 5173), installs missing dependencies, waits until all three respond,
and opens <http://localhost:5173>. Press Ctrl+C to stop everything. Use headphones so the
tutor does not hear itself.
