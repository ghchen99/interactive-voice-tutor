# Interactive voice tutor

An interactive voice AI tutor that guides secondary-school students through
maths with real-time conversation and hands-on activities.

## Specifications

- [Product requirements](./SPEC.md)
- [Technical stack specification](./TECH_STACK_SPEC.md)

## Projects

- [Backend](./backend/README.md): LangGraph tutor agent and voice gateway
- [Frontend](./frontend/README.md): React voice and canvas client

## Run everything

After filling in `backend/.env` (copy `backend/.env.example`), run from the repo root:

```powershell
.\dev.ps1 -Open
```

This starts the Agent Server (port 2024), the voice gateway (port 8000) and the
frontend (port 5173), installs missing dependencies, waits until all three respond,
and opens <http://localhost:5173>. Press Ctrl+C to stop everything.

