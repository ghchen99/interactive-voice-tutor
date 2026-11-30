# Technical stack specification: interactive voice maths tutor

## 1. Purpose

This document defines the implementation architecture for the product
requirements in [SPEC.md](./SPEC.md). It is intentionally separate from the
product specification so that models, hosting choices, and libraries can change
without changing what the product promises.

## 2. Architecture principles

1. **LangGraph is the agent foundation.** Lesson flow, tutoring policy, tool
   selection, and state transitions are implemented as explicit graph nodes and
   edges.
2. **Speech is a replaceable input/output layer.** Speech-to-text (STT) and
   text-to-speech (TTS) are independent adapters behind stable interfaces.
3. **The teaching controller is authoritative.** A voice model does not decide
   whether a mathematical action is correct or silently progress the lesson.
4. **Maths correctness is deterministic.** Symbolic checking and activity
   validators decide correctness; language models interpret intent and produce
   age-appropriate language.
5. **The canvas emits structured events.** The agent reasons over validated
   actions and activity state, not screenshots or arbitrary generated UI.
6. **Azure Foundry is the default AI platform.** The initial deployment should
   use services available through the existing Foundry environment.
7. **Start with one graph.** Specialist graphs or agents are introduced only
   when a measured responsibility needs isolation.

## 3. Recommended stack

| Concern | MVP choice | Notes |
| --- | --- | --- |
| Student web app | Next.js, React, TypeScript | Voice controls, transcript, lesson UI, canvas |
| Realtime browser transport | WebSocket first; WebRTC considered for later media optimisation | Carry audio/control events and canvas updates through authenticated channels |
| STT adapter | Microsoft Foundry `MAI-Transcribe-2-Streaming` | Best-fit starting STT for live partial and committed transcripts |
| TTS adapter | Microsoft Foundry `MAI-Voice-2.1-Flash` | Low-latency, expressive TTS intended for real-time agents and assistants |
| Voice integration | Azure Voice Live API as the preferred integration surface | Can configure MAI Transcribe input and MAI Voice output while keeping agent logic outside the speech layer |
| Tutor agent | Python, LangGraph | Explicit graph state, tools, interrupts, persistence, and evaluable transitions |
| Agent hosting | Microsoft Foundry hosted agent via supported LangGraph hosting | Keep local and hosted execution paths compatible |
| LLM | A Foundry-hosted chat model suitable for tool calling | Deployment name is configuration, not a hard-coded model dependency |
| API and event gateway | Python, FastAPI | Authentication, session routing, speech credentials, events, and canvas actions |
| Maths engine | SymPy plus purpose-built validators | Canonicalise and verify supported algebra only |
| Persistence | PostgreSQL | Session state, activity state, content metadata, evaluation records |
| Testing | Pytest, Playwright, deterministic graph scenarios | Include maths, policy, safety, streaming, and UI tests |
| Observability | OpenTelemetry-compatible tracing plus Foundry/agent evaluation | Trace node, tool, speech, and canvas latency without raw audio by default |

## 4. MAI voice model recommendation

Using STT and TTS as separate components is the recommended design for this
product.

### 4.1 STT

Start with **MAI-Transcribe-2-Streaming** for live student speech.

Reasons:

- it provides partial and final transcript events over a realtime connection;
- it is designed for use with realtime voice-agent workloads;
- it supports language auto-detection and a broad language set;
- it can expose word-level timing and uncertainty that are useful for
  interruptions, transcript display, and diagnostics;
- it integrates with Azure Voice Live and can also be accessed through a
  transcription-only realtime session.

For the MVP, turn boundaries should remain under application control. The
transcription adapter should support explicit commit, configurable silence
handling, and barge-in rather than assuming STT can make all pedagogical turn
decisions.

### 4.2 TTS

Start with **MAI-Voice-2.1-Flash**, not the full-fidelity MAI-Voice-2.1 variant.

Reasons:

- Flash is specifically optimised for low-latency, interactive scenarios;
- it has natural, expressive output suitable for a patient tutor;
- it supports 23 languages and SSML-based expression control;
- standard managed voices avoid the consent, access, and safety requirements of
  custom voice cloning.

Use MAI-Voice-2.1 only for an evaluated fidelity requirement, such as pre-rendered
lesson narration. For interactive turns, latency is a higher-priority product
constraint than maximum studio quality.

Do not use personal or cloned voices in the MVP. If that is considered later,
voice consent, regional availability, child-safety review, and the Foundry
limited-access process must be completed first.

### 4.3 Should the MVP use a speech-to-speech model instead?

Not as the authoritative architecture.

A direct speech-to-speech model can reduce the number of visible components, but
it also couples transcription, response generation, and voice output in a way
that makes the tutor's teaching decisions harder to inspect, test, interrupt,
and coordinate with the canvas. The MVP should preserve explicit text and
structured state at the boundary:

```text
student audio -> STT -> transcript events -> LangGraph tutor
                                          -> tutor response text
                                          -> canvas actions
tutor response text -> TTS -> tutor audio
```

Voice Live may orchestrate the realtime connection and selected speech services
behind that boundary. The STT and TTS adapters remain independently
configurable and testable.

## 5. System components

### 5.1 Student application

Responsibilities:

- request microphone permission;
- stream encoded audio;
- play tutor audio and support immediate cancellation on interruption;
- show microphone, listening, thinking, and speaking states;
- display and recover from transcript and connection errors;
- render the active maths activity;
- send validated interaction events and apply server-authorised canvas actions;
- provide typed input and keyboard/pointer alternatives.

The application must never receive service credentials directly. It obtains
short-lived, least-privilege session tokens from the backend.

### 5.2 Realtime speech layer

Responsibilities:

- connect browser audio to Voice Live or equivalent STT/TTS services;
- emit ordered partial and final transcript events;
- detect and surface turn boundaries and interruptions;
- stream tutor audio;
- guarantee that a cancelled tutor response stops playback and cannot arrive
  later as an active turn.

Suggested contracts:

```ts
interface TranscriptEvent {
  sessionId: string;
  turnId: string;
  kind: "partial" | "final";
  text: string;
  language?: string;
  startedAt: string;
  endedAt?: string;
}

interface SpeechRequest {
  sessionId: string;
  turnId: string;
  text: string;
  voice: string;
  style?: string;
  interruptToken: string;
}
```

### 5.3 LangGraph tutor

The LangGraph tutor owns the pedagogical state and decision flow.

Initial graph responsibilities:

```text
ingest student event
  -> normalise evidence
  -> validate maths
  -> diagnose understanding
  -> choose teaching move
  -> emit canvas action
  -> compose tutor response
  -> request speech
  -> persist state
```

The graph should use dedicated nodes rather than a single monolithic prompt:

| Node | Responsibility |
| --- | --- |
| `ingest_event` | Order transcripts and canvas events into a turn |
| `normalise_evidence` | Convert language and interaction into typed evidence |
| `validate_work` | Call deterministic maths and activity validators |
| `diagnose` | Update understanding and likely misconceptions |
| `select_move` | Choose wait, question, hint, explanation, demonstration, or verify |
| `plan_canvas_action` | Request a permitted activity operation |
| `compose_response` | Produce concise, age-appropriate tutor text |
| `safety_gate` | Enforce scope, privacy, and age-safety policy |
| `persist_turn` | Commit the new state and audit/evaluation metadata |

Routing is explicit and evaluated. A language model may propose a move inside a
node, but graph policy must reject unsupported transitions.

### 5.4 Tutor state

The durable state is a typed contract, not implicit conversation history:

```ts
interface TutorState {
  sessionId: string;
  lessonId: string;
  activityId: string;
  currentObjective: string;
  concept: string;
  understanding:
    | "unknown"
    | "emerging"
    | "developing"
    | "secure";
  misconceptions: string[];
  hintLevel: 0 | 1 | 2 | 3 | 4;
  awaitingStudent: boolean;
  lastTutorMove?: {
    type: "question" | "hint" | "explanation" | "demonstration" | "verify";
    text: string;
    turnId: string;
  };
  evidence: StudentEvidence[];
  activityState: object;
  conversationSummary: string;
  redLinesTriggered: string[];
}
```

State transitions must be idempotent by session ID, turn ID, and event ID.

### 5.5 Canvas and maths services

The canvas is a constrained component system. It exposes commands and events from
a typed schema.

MVP activities:

1. balance model;
2. linear-equation manipulator;
3. transfer problem.

Possible student event:

```json
{
  "type": "student.action",
  "eventId": "evt-123",
  "sessionId": "session-456",
  "activityId": "equation-1",
  "action": "subtract",
  "target": "both_sides",
  "value": "5",
  "resultingExpression": "3x + 5 - 5 = 20 - 5"
}
```

Possible tutor command:

```json
{
  "type": "canvas.action",
  "commandId": "cmd-789",
  "activityId": "equation-1",
  "action": "highlight",
  "target": "constant_term",
  "reason": "prompt_inverse_operation"
}
```

All maths operations are validated server-side before state is committed.

### 5.6 Session and content data

PostgreSQL stores:

- lesson and activity definitions;
- current session and graph checkpoint references;
- structured student actions;
- tutor moves and hint levels;
- evaluated learning outcomes;
- aggregate operational and evaluation telemetry.

Raw audio is not stored by default. Transcript retention and evaluation fields
must have explicit retention policies. Child data, if collected, must be
minimised and access-controlled.

## 6. Realtime turn protocol

A complete turn should be ordered as follows:

1. Browser opens a session and receives scoped ephemeral credentials.
2. STT emits partial transcript events.
3. Browser sends/associates canvas actions with the current turn.
4. STT emits a committed final transcript.
5. The gateway submits an ordered `student_turn` to LangGraph.
6. The graph validates work, updates state, and produces:
   - tutor response text;
   - zero or one authorised canvas action;
   - next-state markers.
7. TTS streams the response and the browser displays matching text.
8. An interruption, explicit stop, or failed turn cancels TTS and marks the graph
   response as interrupted.

Recommended event envelope:

```json
{
  "id": "01J...",
  "sessionId": "session-456",
  "turnId": "turn-12",
  "sequence": 4,
  "type": "transcript.final",
  "timestamp": "2026-01-01T12:00:00Z",
  "payload": {}
}
```

The gateway must reject stale, duplicated, or out-of-order events that would
otherwise produce contradictory canvas or teaching state.

## 7. Model boundaries and prompt policy

Use models for:

- interpreting the student's intent and natural-language reasoning;
- detecting candidate misconceptions;
- composing concise Socratic questions and feedback;
- summarising completed turns.

Do not use models as the sole authority for:

- algebraic equivalence;
- permitted canvas operations;
- lesson progression;
- safety red-line handling;
- event ordering;
- audio retention or access control.

The response-generation context should include:

- current lesson and objective;
- current allowed teaching moves;
- selected hint level;
- structured student evidence;
- deterministic validation result;
- known misconceptions;
- concise style and age constraints.

Prompts should return schema-validated output, for example:

```json
{
  "move": "question",
  "text": "What operation could undo adding five?",
  "canvasCommand": {
    "action": "highlight",
    "target": "constant_term"
  },
  "nextHintLevel": 1,
  "evidenceReferenced": ["student.said", "canvas.action"]
}
```

## 8. Foundry deployment

The preferred deployment is a Foundry-hosted LangGraph agent for the tutor
graph, with the web app and realtime gateway as separately deployable services.
The LangGraph project should remain runnable locally and export its compiled
graph through the supported Foundry hosting integration.

Configuration must contain:

- Foundry project and model deployment identifiers;
- STT deployment/model name;
- TTS voice and model name;
- supported region and fallback configuration;
- PostgreSQL connection information from a secret store;
- allowed origins and authentication policy;
- data retention settings.

No model deployment name, voice name, endpoint, or API key should be hard-coded
in source.

## 9. Failure handling

| Failure | Required behaviour |
| --- | --- |
| STT disconnect | Keep the lesson state, display reconnecting, and offer retry or typed input |
| Partial transcription never finalises | Commit only after explicit timeout handling and mark transcript uncertainty |
| TTS failure | Display the tutor text and continue with typed/canvas interaction |
| Invalid canvas command | Reject it, log the violation, and keep the last valid canvas state |
| Maths validator uncertainty | Ask for clarification or a supported input form |
| Agent/LLM timeout | Present an explicit retry; do not invent a success response |
| Lost session checkpoint | Start a recoverable state rather than silently continuing with stale context |

## 10. Security and privacy

- Browser clients use short-lived credentials, never reusable service keys.
- Service identities use least-privilege access to Foundry and data stores.
- Encrypt data in transit and at rest.
- Do not place personal information or student transcripts in prompts beyond the
  minimum required context.
- Redact secrets, tokens, and raw audio from logs and traces.
- Record consent and retention metadata for any approved transcription/audio
  evaluation dataset.
- Add a deletion path for stored session data before enabling named accounts.
- Treat generated tutor output and canvas commands as untrusted until schema and
  policy validation succeeds.

## 11. Testing and evaluation

### 11.1 Unit tests

- graph transitions and hint escalation;
- event ordering and idempotency;
- maths validators and canonicalisation;
- state serialisation and checkpoint recovery;
- prompt-output schema validation;
- safety and role-boundary guards.

### 11.2 Scenario tests

Maintain deterministic scenarios for:

- correct immediate reasoning;
- correct final answer with weak explanation;
- partial operation;
- operation applied to one side;
- sign misconception;
- no response;
- repeated requests for the answer;
- off-topic and personal requests;
- interrupted tutor speech;
- STT retry and text fallback.

### 11.3 End-to-end tests

Use Playwright to verify:

- microphone states;
- partial/final transcript handling;
- interruption and playback cancellation;
- canvas action and tutor response alignment;
- typed-input fallback;
- page reload/reconnect behaviour;
- accessibility controls.

### 11.4 Product-quality evaluation

Evaluate teaching quality on a versioned, human-reviewed corpus. Measure:

- early answer leakage;
- appropriateness of hint level;
- alignment between feedback and student evidence;
- correctness;
- age appropriateness;
- misconception resolution;
- transfer-problem performance;
- speech and end-to-end latency.

## 12. Technical acceptance criteria

The MVP stack is complete when:

1. A LangGraph tutor can be run locally and hosted through the supported Foundry
   integration with the same graph contract.
2. STT and TTS providers can be swapped through configuration and adapters
   without changing graph state or product behaviour.
3. `MAI-Transcribe-2-Streaming` partial/final events and
   `MAI-Voice-2.1-Flash` output have integration coverage in the chosen Foundry
   region.
4. Canvas actions are type-checked, permissioned, deterministic, idempotent, and
   visible in traces.
5. Every mathematical result in the lesson is verified by a deterministic
   validator before the tutor marks it correct.
6. Session recovery, interruption, typed fallback, and explicit failure states
   pass end-to-end tests.
7. Raw audio is absent from default application logs and persistent storage.

## 13. Decisions to validate in a spike

Before implementing the full MVP, run a small technical spike to confirm:

1. whether Voice Live with the selected STT and TTS models is available in the
   existing Foundry resource's region;
2. actual time-to-first-transcript, final-commit latency, and
   time-to-first-audio against the product latency budget;
3. interruption and barge-in behaviour with browser microphone capture;
4. exact hosted LangGraph packaging and checkpoint persistence support;
5. transcription quality for students reading equations and expressing
   mathematical language;
6. cost per 10-15 minute lesson under expected usage;
7. whether client-side VAD improves turn detection enough to justify its added
   complexity.

The spike should compare individual STT and TTS components against one direct
realtime speech model on quality, latency, interruption, observability, canvas
synchronisation, and cost. The architecture above remains the recommended
baseline unless measured evidence clearly favours the alternative.

## 14. Official references

- [MAI-Voice in Azure Speech](https://learn.microsoft.com/azure/ai-services/speech-service/mai-voices)
- [MAI-Transcribe in Azure Speech](https://learn.microsoft.com/azure/ai-services/speech-service/mai-transcribe)
- [MAI-Transcribe-2-Streaming realtime API](https://learn.microsoft.com/azure/ai-services/speech-service/mai-transcribe-2-streaming-realtime)
- [Voice Live API](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live-how-to)
- [Host LangGraph agents as Foundry hosted agents](https://learn.microsoft.com/azure/foundry/how-to/develop/langchain-hosted-agents)

Model names, regions, availability, and pricing are release-time facts. Reconfirm
them in the target Foundry resource before implementation and deployment.

