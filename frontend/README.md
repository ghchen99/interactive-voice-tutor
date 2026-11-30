# Frontend

React 19 + TypeScript + Vite + Tailwind CSS v4 + shadcn/ui client for the voice tutor.

- **Tutor panel**: start, mute and end a voice lesson, live transcript and a typed fallback.
- **Canvas**: tabs for each item the tutor opens, for any topic. Students work by typing,
  dragging, sorting, matching, filling labels on diagrams and concept maps, answering
  questions and running Python, not by drawing, so the tutor receives structured work
  instead of screenshots.

## Run

Start the backend first (see `../backend/README.md`), then:

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server proxies:

| Path | Target |
| --- | --- |
| `/ws` | Voice gateway WebSocket on `127.0.0.1:8000` |
| `/pyodide/` | Pinned Pyodide build on jsDelivr, served same-origin for the Python worker |

## Structure

| Path | Purpose |
| --- | --- |
| `src/lib/protocol.ts` | WebSocket and canvas types shared with `backend/src/voice/session.py` |
| `src/lib/widgets.gen.ts` | Widget props and response types generated from `../contracts/widgets.schema.json` (`npm run contracts`); do not edit |
| `src/hooks/useTutorSession.ts` | WebSocket, microphone, playback, transcript and canvas state |
| `src/lib/audio.ts` | 16 kHz PCM16 mic capture and gapless 24 kHz PCM playback |
| `src/lib/python-runner.ts`, `public/pyodide-worker.mjs` | Runs student Python in a module worker with a timeout |
| `src/components/canvas/registry.ts` | One renderer per backend widget; the build fails if a widget has no renderer |
| `src/components/canvas/` | Widget renderers: card, working, free response, questions, table, order, categorise, match, timeline, concept map (React Flow + ELK), chart (Vega-Lite), diagram and code. Concept map, chart and code are lazy-loaded |

To add a widget: add it to the backend registry, export the contract, run
`npm run contracts`, then add a component and a `WIDGETS` entry in `registry.ts`.

## Notes

- This project uses Vite 7. Vite 8's native Rolldown binding is blocked by Windows
  Smart App Control on the development machine.
- Pyodide 314 only runs in module workers, so the worker is `pyodide-worker.mjs`.

## Checks

```powershell
npm run build
npm run lint
```
