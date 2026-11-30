import { lazy, Suspense } from "react"
import { BarChart3Icon, CodeIcon, FlaskConicalIcon, ListChecksIcon, PencilLineIcon, ShapesIcon } from "lucide-react"

import type { CodeResponse } from "@/components/canvas/CodeCanvas"
import { DiagramCanvas } from "@/components/canvas/DiagramCanvas"
import { ItemShell } from "@/components/canvas/ItemShell"
import { QuestionsCanvas } from "@/components/canvas/QuestionsCanvas"
import { TableCanvas } from "@/components/canvas/TableCanvas"
import { WorkingCanvas } from "@/components/canvas/WorkingCanvas"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { TutorSession } from "@/hooks/useTutorSession"
import type { CanvasItem, CanvasResponse } from "@/lib/protocol"

// The code editor is large, so load it only when the tutor opens a code canvas.
const CodeCanvas = lazy(() => import("@/components/canvas/CodeCanvas").then((m) => ({ default: m.CodeCanvas })))

const KIND_ICONS = {
  working: PencilLineIcon,
  code: CodeIcon,
  diagram: ShapesIcon,
  table: BarChart3Icon,
  questions: ListChecksIcon,
} as const

const DESCRIPTIONS: Record<CanvasItem["kind"], string> = {
  working: "Write one step per line. Press Enter for a new step.",
  code: "Edit the code, run it, then ask the tutor to check.",
  diagram: "Look closely and fill in any missing labels.",
  table: "Fill in the blank cells.",
  questions: "Answer each question.",
}

function field<T>(response: CanvasResponse | undefined, key: string, fallback: T): T {
  return response && key in response ? ((response as Record<string, unknown>)[key] as T) : fallback
}

function ItemBody({ item, session }: { item: CanvasItem; session: TutorSession }) {
  const response = session.responses[item.id]
  const update = (next: CanvasResponse) => session.updateResponse(item.id, next)
  switch (item.kind) {
    case "working":
      return <WorkingCanvas item={item} lines={field(response, "lines", [])} onChange={(lines) => update({ lines })} />
    case "code":
      return (
        <Suspense fallback={<p className="text-sm text-muted-foreground">Loading editor…</p>}>
          <CodeCanvas item={item} response={response as CodeResponse | undefined} onChange={update} />
        </Suspense>
      )
    case "diagram":
      return <DiagramCanvas item={item} labels={field(response, "labels", {})} onChange={(labels) => update({ labels })} />
    case "table":
      return <TableCanvas item={item} cells={field(response, "cells", {})} onChange={(cells) => update({ cells })} />
    case "questions":
      return <QuestionsCanvas item={item} answers={field(response, "answers", {})} onChange={(answers) => update({ answers })} />
  }
}

function EmptyCanvas() {
  const ideas = [
    { icon: PencilLineIcon, text: "Help me solve 3x + 5 = 20" },
    { icon: ShapesIcon, text: "Show me the forces on a box on a slope" },
    { icon: FlaskConicalIcon, text: "Quiz me on the parts of an animal cell" },
    { icon: CodeIcon, text: "Help me write a Python function to find the average" },
  ]
  return (
    <div className="flex h-full flex-col items-center justify-center gap-6 p-10 text-center">
      <div className="space-y-2">
        <h2 className="text-xl font-semibold tracking-tight">Your shared canvas</h2>
        <p className="max-w-md text-sm text-muted-foreground">
          The tutor opens working-out, diagrams, tables, quizzes and code here. You answer by typing, running code and
          filling in labels, and the tutor reads it directly.
        </p>
      </div>
      <ul className="grid w-full max-w-lg gap-2 sm:grid-cols-2">
        {ideas.map((idea) => (
          <li key={idea.text} className="flex items-center gap-3 rounded-xl border bg-card px-4 py-3 text-left text-sm shadow-xs">
            <idea.icon className="size-4 shrink-0 text-muted-foreground" />
            <span>“{idea.text}”</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function CanvasWorkspace({ session }: { session: TutorSession }) {
  const active = session.items.find((item) => item.id === session.activeItemId) ?? session.items.at(-1)
  if (!active) return <EmptyCanvas />
  return (
    <div className="flex h-full flex-col gap-4 overflow-hidden p-4 lg:p-6">
      <Tabs value={active.id} onValueChange={session.selectItem}>
        <TabsList className="h-auto max-w-full flex-wrap justify-start">
          {session.items.map((item) => {
            const Icon = KIND_ICONS[item.kind]
            return (
              <TabsTrigger key={item.id} value={item.id} className="max-w-56 gap-1.5">
                <Icon />
                <span className="truncate">{item.title}</span>
              </TabsTrigger>
            )
          })}
        </TabsList>
      </Tabs>
      <div className="min-h-0 flex-1 overflow-y-auto pb-6">
        <ItemShell
          key={active.id}
          item={active}
          description={DESCRIPTIONS[active.kind]}
          canSubmit={session.connected}
          onSubmit={() => session.submitItem(active)}
        >
          <ItemBody item={active} session={session} />
        </ItemShell>
      </div>
    </div>
  )
}
