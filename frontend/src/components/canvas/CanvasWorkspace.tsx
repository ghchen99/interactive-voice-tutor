import { Suspense, type ComponentType } from "react"
import {
  BrainCircuitIcon,
  CalendarRangeIcon,
  CircleHelpIcon,
  CodeIcon,
  FishIcon,
  LayersIcon,
  LoaderCircleIcon,
  MessageSquareQuoteIcon,
  MicIcon,
  MusicIcon,
  PencilLineIcon,
  ShapesIcon,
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
    <Suspense
      fallback={
        <p className="flex items-center gap-2 text-sm text-muted-foreground">
          <LoaderCircleIcon className="size-4 animate-spin" />
          Preparing activity…
        </p>
      }
    >
      <Component item={item} response={session.responses[item.id]} onChange={(response) => session.updateResponse(item.id, response)} />
    </Suspense>
  )
}

const SUGGESTIONS = [
  { subject: "Biology", icon: FishIcon, text: "Teach me about harbour seals" },
  { subject: "History", icon: CalendarRangeIcon, text: "Quiz me on the Chinese dynasties" },
  { subject: "Music", icon: MusicIcon, text: "Explain major and minor chords" },
  { subject: "Maths", icon: PencilLineIcon, text: "Help me solve 3x + 5 = 20" },
  { subject: "Computer science", icon: BrainCircuitIcon, text: "How does a neural network learn?" },
  { subject: "Programming", icon: CodeIcon, text: "Help me write a Python function to find the average" },
]

const STEPS = [
  { icon: MicIcon, title: "Ask out loud", text: "Start the lesson and tell the tutor what you want to learn." },
  { icon: ShapesIcon, title: "Work on the canvas", text: "Explainers, quizzes, diagrams, charts and code appear here." },
  { icon: MessageSquareQuoteIcon, title: "Get feedback", text: "The tutor reads your answers and guides your next step." },
]

function EmptyCanvas() {
  return (
    <div className="flex h-full overflow-y-auto">
      <div className="m-auto w-full max-w-3xl space-y-10 p-6 lg:p-10">
        <div className="space-y-3 text-center">
          <p className="text-[11px] font-semibold tracking-widest text-primary uppercase">Lesson workspace</p>
          <h2 className="font-heading text-3xl font-semibold tracking-tight text-balance lg:text-4xl">
            What would you like to learn today?
          </h2>
          <p className="mx-auto max-w-xl text-sm text-pretty text-muted-foreground">
            Your tutor builds interactive activities here as you talk, and reads your answers directly so it can
            explain, hint and check your understanding.
          </p>
        </div>

        <ol className="grid gap-3 sm:grid-cols-3">
          {STEPS.map((step, index) => (
            <li key={step.title} className="rounded-xl border bg-card p-4 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <span className="flex size-6 items-center justify-center rounded-full bg-primary text-[11px] font-semibold text-primary-foreground">
                  {index + 1}
                </span>
                <step.icon className="size-4 text-muted-foreground" />
              </div>
              <p className="text-sm font-semibold">{step.title}</p>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{step.text}</p>
            </li>
          ))}
        </ol>

        <div className="space-y-3">
          <p className="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">Try asking</p>
          <ul className="grid gap-2.5 sm:grid-cols-2">
            {SUGGESTIONS.map((idea) => (
              <li key={idea.text} className="flex items-start gap-3 rounded-xl border bg-card px-4 py-3 text-left shadow-xs">
                <div className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                  <idea.icon className="size-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{idea.subject}</p>
                  <p className="text-sm">“{idea.text}”</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  )
}

export function CanvasWorkspace({ session }: { session: TutorSession }) {
  const active = session.items.find((item) => item.id === session.activeItemId) ?? session.items.at(-1)
  if (!active) return <EmptyCanvas />
  const definition = getWidget(active.widget)
  return (
    <div className="flex h-full flex-col overflow-hidden">
      <div className="flex shrink-0 items-center gap-3 border-b bg-card/80 px-4 py-2.5 backdrop-blur lg:px-6">
        <div className="hidden items-center gap-1.5 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase sm:flex">
          <LayersIcon className="size-3.5" />
          Activities
        </div>
        <Tabs value={active.id} onValueChange={session.selectItem} className="min-w-0 flex-1">
          <TabsList className="h-auto max-w-full flex-wrap justify-start">
            {session.items.map((item, index) => {
              const Icon = getWidget(item.widget)?.icon ?? CircleHelpIcon
              return (
                <TabsTrigger key={item.id} value={item.id} className="max-w-56 gap-1.5">
                  <span className="text-[10px] font-semibold text-muted-foreground tabular-nums">{index + 1}</span>
                  <Icon />
                  <span className="truncate">{item.title}</span>
                </TabsTrigger>
              )
            })}
          </TabsList>
        </Tabs>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-4 pb-10 lg:p-8">
        <ItemShell
          key={active.id}
          item={active}
          icon={definition?.icon}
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
