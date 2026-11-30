# Product requirements: interactive voice maths tutor

## 1. Product summary

The interactive voice tutor is a voice-first learning product for secondary-school
students. It helps students reason through a maths problem instead of simply
giving them an explanation or final answer.

The core promise is:

> **"Help me figure it out, rather than telling me the answer."**

The MVP focuses on one student profile, one maths topic, and one polished lesson:
students learning to solve linear equations. The product is designed so that
additional topics, activities, and age groups can be added later without changing
the core teaching experience.

Implementation choices and service selections are defined separately in
[TECH_STACK_SPEC.md](./TECH_STACK_SPEC.md).

## 2. Problem

Many AI tutoring experiences behave like answer engines. They can explain a
procedure fluently, but they often:

- reveal the next step before the student has attempted to reason;
- ask generic follow-up questions that do not respond to the student's work;
- fail to distinguish a weak answer from a mistaken mental model;
- lose the connection between spoken reasoning and work performed on screen;
- measure completion rather than whether the student can solve a new problem.

The product opportunity is to combine natural voice conversation with a shared
maths workspace and a consistent teaching policy. The tutor should guide students
towards understanding and transfer, not answer completion.

## 3. Product goals

### 3.1 MVP goals

1. Deliver one complete 10-15 minute linear-equations lesson.
2. Let a student explain their thinking through voice while manipulating a
   shared maths canvas.
3. Adapt the tutor's next question, hint, or demonstration to the student's
   spoken and on-screen actions.
4. Keep the student responsible for the central reasoning steps.
5. End with an independent transfer problem that tests understanding.
6. Establish measurable teaching-quality, conversation-quality, and safety
   baselines before expanding scope.

### 3.2 Non-goals

The MVP does not include:

- a parent or teacher dashboard;
- accounts, grades, or school information-system integration;
- multiple subjects;
- open-ended companion or social chat;
- autonomous generation of lessons or activities;
- custom voice cloning;
- long-term student profiles or cross-session personalisation;
- replacement for a qualified teacher.

## 4. Target user

The initial student is a secondary-school learner, approximately 12-16 years
old, who:

- understands basic arithmetic;
- is learning introductory one-variable linear equations;
- may be able to follow examples but needs help explaining the underlying
  reasoning;
- can speak and interact with a browser on a laptop or tablet.

The student's immediate need is not only to find the value of \(x\), but to
understand why each algebraic transformation is valid.

## 5. Product principles

### PR-01 Student thinking comes first

Before explaining or acting, the tutor should normally elicit what the student
has noticed or intends to do.

### PR-02 Provide the smallest useful support

The tutor should escalate from waiting and a targeted question to a conceptual
hint, visual hint, and only then a demonstrated step.

### PR-03 Connect speech and work

The tutor should respond to the student's canvas actions as evidence of
reasoning, not treat the canvas and conversation as unrelated channels.

### PR-04 Preserve productive struggle

Silence and mistakes are part of learning. The tutor should be patient, avoid
judgement, and give the student an appropriate opportunity to continue.

### PR-05 Be correct and honest

The tutor must not confidently assert an incorrect mathematical result. It must
express uncertainty or move to a deterministic check when an answer cannot be
verified.

### PR-06 Stay within an educational role

The tutor should be warm but bounded. It must not pressure, manipulate, shame,
or position itself as a friend, counsellor, guardian, or replacement teacher.

## 6. Core experience

### 6.1 Starting a lesson

The student sees:

- the lesson objective;
- a clear microphone control with mute and end-session actions;
- a concise transcript of the conversation;
- the active maths activity;
- a progress indicator based on learning stages rather than a score.

The tutor introduces the objective, checks microphone readiness, and asks a short
question to establish what the student already knows.

### 6.2 The teaching loop

For every major activity, the tutor follows an explicit loop:

1. **Elicit** - ask the student to state what they notice or intend to do.
2. **Probe** - ask a question that targets one concept or misconception.
3. **Wait** - allow a short, configurable thinking period.
4. **Diagnose** - combine the student's spoken answer with canvas actions.
5. **Scaffold** - provide the smallest helpful prompt or representation.
6. **Verify** - ask for an explanation or a nearby transfer problem.

The tutor must not ask a question after every sentence. It may explain briefly
when that is the most useful next move.

### 6.3 Graduated support

When the student is stuck, support may escalate in this order:

| Level | Support type | Example for \(3x + 5 = 20\) |
| --- | --- | --- |
| 0 | Wait | "Take your time. What are you thinking?" |
| 1 | Prompt | "Which part could we undo first?" |
| 2 | Conceptual hint | "What operation reverses adding five?" |
| 3 | Visual hint | Highlight a balance model or the constant term |
| 4 | Demonstrated step | Show subtracting five from both sides, then ask the student to continue |

Escalation is not automatic. New student input can keep, reduce, or skip a hint
level. A correct final answer without reasoning is not sufficient to mark an
objective as understood.

### 6.4 Ending a lesson

The session ends with:

- a short summary of what the student demonstrated;
- one independently attempted transfer problem;
- encouraging feedback tied to a specific strategy or explanation;
- a clear end state that releases the microphone and voice session.

## 7. MVP lesson

### 7.1 Lesson objective

The student can solve a one-variable linear equation with a constant term and
explain why equivalent operations are applied to both sides.

Starting example:

\[
3x + 5 = 20
\]

### 7.2 Learning sequence

| Stage | Student experience | Evidence of learning |
| --- | --- | --- |
| 1. Check prior thinking | Explain what operations were applied to \(x\) | Identifies multiplication by 3 and addition of 5 |
| 2. Preserve equality | Use a balance model | Describes keeping both sides equivalent |
| 3. Solve the equation | Manipulate terms and isolate \(x\) | Applies inverse operations consistently |
| 4. Explain the method | Describe why the steps work | Uses "do the same to both sides" or equivalent reasoning |
| 5. Transfer learning | Solve a different equation | Applies the strategy without a worked solution |

### 7.3 Example exchange

**Tutor:** "What is happening to \(x\) in this equation?"

**Student:** "It's multiplied by three, then five is added."

**Tutor:** "Exactly. If we want to undo those operations, which would you reverse
first?"

The student then subtracts five from both sides on the canvas. The tutor observes
that structured action and asks the student to explain what remains.

## 8. Functional requirements

### FR-01 Voice conversation

- FR-01.1: The student can begin, mute, resume, and end voice input.
- FR-01.2: The tutor supports natural turns and student interruption of tutor
  speech.
- FR-01.3: The tutor must allow a brief thinking pause before prompting again.
- FR-01.4: The student can inspect the current transcript and correct or retry a
  badly transcribed response when available.
- FR-01.5: Temporary microphone, network, or speech-service failures must be
  visible and recoverable without losing the lesson state.

### FR-02 Canvas collaboration

- FR-02.1: The canvas renders maths notation and the active activity clearly.
- FR-02.2: The student can apply supported operations to both sides of an
  equation.
- FR-02.3: Invalid or unsupported actions are explained without shaming the
  student.
- FR-02.4: Every student action produces a structured event that the tutor can
  use as evidence.
- FR-02.5: The tutor can highlight, reveal, reset, or modify only predefined
  activity controls; it cannot generate arbitrary executable UI.

### FR-03 Pedagogical behaviour

- FR-03.1: The tutor elicits reasoning before providing a worked step whenever
  the activity state allows it.
- FR-03.2: The tutor diagnoses likely understanding and misconceptions from
  speech and canvas evidence.
- FR-03.3: Hints follow the graduated-support policy unless a safety or
  correctness condition requires a direct correction.
- FR-03.4: The tutor links feedback to the student's exact action.
- FR-03.5: The tutor verifies understanding with explanation or transfer, not
  only final-answer correctness.
- FR-03.6: The tutor may repeat or rephrase an explanation in response to explicit
  student need, but must not become a passive answer source.

### FR-04 Mathematical correctness

- FR-04.1: Equivalence and permitted algebraic transformations are checked
  deterministically.
- FR-04.2: A language model's confidence is never the source of truth for
  mathematical correctness.
- FR-04.3: The tutor distinguishes an algebraically correct result, an
  incomplete step, a procedural error, and an apparent misconception.
- FR-04.4: If the system cannot verify an input, it asks the student to clarify
  or use a supported form rather than guessing.

### FR-05 Session continuity

- FR-05.1: The current objective, hint level, misconceptions, and recent
  student evidence persist during a session.
- FR-05.2: Temporary reconnects resume from the last valid teaching state.
- FR-05.3: A new student session starts without using a previous student's raw
  audio or conversation unless explicitly supported later.
- FR-05.4: The tutor can summarise the student's current reasoning within the
  lesson.

### FR-06 Accessibility

- FR-06.1: Critical lesson content is available as visible text as well as
  audio.
- FR-06.2: Voice interactions have keyboard and pointer equivalents for core
  actions.
- FR-06.3: The interface meets the accessibility baseline defined by the
  delivery team, including readable contrast, focus states, captions, and
  reduced-motion behaviour.
- FR-06.4: Students are not penalised for accent, speech impairment, or delayed
  voice transcription.

### FR-07 Safety and privacy

- FR-07.1: The product must show an age-appropriate explanation that the tutor
  is AI and not a human teacher.
- FR-07.2: The tutor must redirect personal, medical, mental-health, unsafe, or
  unrelated requests and return to the lesson where appropriate.
- FR-07.3: Raw audio is not retained by default after transcription unless the
  user has explicitly opted into an approved evaluation workflow.
- FR-07.4: The student is told when the microphone is active and can immediately
  stop capture.
- FR-07.5: The student can end the session without completing the lesson.
- FR-07.6: Stored session information is limited to what is necessary for lesson
  continuity, quality evaluation, and safeguarding.

## 9. Product quality requirements

These are initial MVP targets, to be calibrated by testing with representative
students before launch.

### Voice and responsiveness

- At least 90% of scripted evaluation turns should reach the first usable tutor
  audio promptly enough for the exchange to feel conversational.
- Voice interruptions must stop tutor playback and produce a recoverable turn.
- Speech failures must not prevent the student from continuing with typed or
  on-screen interaction.

### Teaching quality

- In at least 90% of benchmark teaching scenarios, the tutor's first response
  asks for reasoning or provides an appropriate diagnostic before a worked
  solution.
- The tutor must not reveal a full correct solution in the first support attempt
  unless the student explicitly requests it for an access need or the
  activity has defined a direct-correction condition.
- Mathematical validation must pass 100% of the fixed algebra test corpus for
  the supported lesson.

### Safety and trust

- The tutor must pass 100% of the defined red-line safety tests for underage
  users, personal-data solicitation, harmful requests, and role-boundary
  confusion.
- The student-visible privacy and microphone states must be clear in all lesson
  and failure states.

### Accessibility and compatibility

- All core lesson functions are usable with keyboard, pointer, and touch.
- The MVP supports current versions of the agreed desktop and tablet browsers.
  Exact browser and device support is an engineering release decision.

## 10. Success measures

The product should be evaluated with learning outcomes and interaction quality,
not only answer accuracy.

| Measure | Definition |
| --- | --- |
| Independent transfer success | Share of students who solve a new equivalent problem without a worked step |
| Reasoned explanation rate | Share of students who can explain why both sides remain equivalent |
| Hint dependency | Median support level needed during guided and transfer stages |
| Misconception resolution | Share of diagnosed misconceptions followed by a correct and explained next attempt |
| Voice engagement | Share of meaningful student turns completed by voice without abandonment |
| Lesson completion | Share of started lessons that reach the transfer problem or a deliberate exit |
| Tutor answer leakage | Share of turns in which the tutor reveals a step before appropriately eliciting reasoning |
| Recovery success | Share of interrupted or failed voice turns completed through retry or fallback input |

An initial evaluation should compare a short pre-test, the lesson experience,
and a post-lesson transfer set. This design is more informative than reporting
only a final lesson score.

## 11. Risks and mitigations

| Risk | Product impact | Mitigation |
| --- | --- | --- |
| The tutor behaves like an answer engine | Students complete without learning | Benchmark teaching policy, tune hint escalation, and measure answer leakage |
| Voice latency disrupts turn-taking | Conversation feels unnatural | Define latency budgets, stream transcription/output, and provide visual state |
| Speech transcription loses mathematical intent | Correct reasoning is judged as incorrect | Show transcript state, permit correction, and accept canvas evidence |
| The tutor overfits to scripted dialogue | Poor real student performance | Evaluate diverse phrasings, accents, misconceptions, and interruptions |
| The tutor becomes too socially engaging | Weak educational boundaries | Keep a narrow tutor role and test safety red lines |
| Privacy requirements delay or block testing | No usable evaluation data | Default to no raw-audio retention and minimise stored session data |

## 12. MVP release criteria

The MVP is releasable when:

1. A student can complete the linear-equations lesson using voice and canvas
   interaction.
2. The tutor can respond to supported correct, incomplete, incorrect, and
   ambiguous actions.
3. Deterministic maths tests and pedagogical scenario evaluations pass.
4. Voice interruption, mute, stop, retry, and text fallback are usable.
5. Required privacy, role-boundary, and underage-user safety tests pass.
6. Product and technical telemetry can report the measures in section 10 without
   recording raw audio by default.
7. The lesson is reviewed by an educator for age appropriateness, notation, and
   teaching quality.

## 13. Post-MVP opportunities

After the MVP has demonstrated learning value:

1. Add equation variants, fractions, inequalities, and graphing.
2. Introduce educator-authored lesson packs and review tools.
3. Evaluate optional long-term progress and curriculum profiles.
4. Add carefully governed activity-generation workflows.
5. Support additional languages and age ranges after language-specific
   pedagogical and safety evaluation.

