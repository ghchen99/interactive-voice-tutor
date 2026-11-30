import { Suspense, type ComponentType } from "react"
import {
  BrainCircuitIcon,
  CalendarRangeIcon,
  CircleHelpIcon,
  CodeIcon,
  FishIcon,
  MusicIcon,
  PencilLineIcon,
} from "lucide-react"

import { ItemShell } from "@/components/canvas/ItemShell"
import { getWidget } from "@/components/canvas/registry"
import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { TutorSession } from "@/hooks/useTutorSession"
import type { CanvasItem, WidgetName } from "@/lib/protocol"

function ItemBody({ item, session }: { item: CanvasItem; session: TutorSession }) {
  const definition = getWidget(item.widget)
  if (!definition) {
    return (
      <p className="text-sm text-muted-foreground">
        This activity needs a newer version of the app. Ask the tutor to show it another way.
      </p>
    )
  }
  const Component = definition.component as ComponentType<WidgetViewProps<WidgetName>>
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
      <Component item={item} response={session.responses[item.id]} onChange={(response) => session.updateResponse(item.id, response)} />
    </Suspense>
  )
}

function EmptyCanvas() {
  const ideas = [
    { icon: FishIcon, text: "Teach me about harbour seals" },
    { icon: CalendarRangeIcon, text: "Quiz me on the Chinese dynasties" },
    { icon: MusicIcon, text: "Explain major and minor chords" },
    { icon: PencilLineIcon, text: "Help me solve 3x + 5 = 20" },
    { icon: BrainCircuitIcon, text: "How does a neural network learn?" },
    { icon: CodeIcon, text: "Help me write a Python function to find the average" },
  ]
  return (
    <div className="flex h-full flex-col items-center justify-center gap-6 p-10 text-center">
      <div className="space-y-2">
        <h2 className="text-xl font-semibold tracking-tight">Your shared canvas</h2>
        <p className="max-w-md text-sm text-muted-foreground">
          Ask about anything. The tutor opens explainers, timelines, concept maps, charts, sorting tasks, quizzes,
          diagrams and code here, and reads your answers directly.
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
  const definition = getWidget(active.widget)
  return (
    <div className="flex h-full flex-col gap-4 overflow-hidden p-4 lg:p-6">
      <Tabs value={active.id} onValueChange={session.selectItem}>
        <TabsList className="h-auto max-w-full flex-wrap justify-start">
          {session.items.map((item) => {
            const Icon = getWidget(item.widget)?.icon ?? CircleHelpIcon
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
          description={definition?.hint}
          interactive={definition?.interactive ?? false}
          canSubmit={session.connected}
          onSubmit={() => session.submitItem(active)}
        >
          <ItemBody item={active} session={session} />
        </ItemShell>
      </div>
    </div>
  )
}
