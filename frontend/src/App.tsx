import { GraduationCapIcon } from "lucide-react"
import { useEffect } from "react"
import { toast } from "sonner"

import { CanvasWorkspace } from "@/components/canvas/CanvasWorkspace"
import { TutorPanel } from "@/components/TutorPanel"
import { useTutorSession, type TutorSession } from "@/hooks/useTutorSession"
import { cn } from "@/lib/utils"

function SessionBadge({ session }: { session: TutorSession }) {
  const live = session.connected
  const label = live ? "Lesson in progress" : session.status === "connecting" ? "Connecting…" : "No active lesson"
  return (
    <div className="flex items-center gap-2 rounded-full border bg-card px-3 py-1 text-xs font-medium text-muted-foreground shadow-xs">
      <span className="relative flex size-2">
        {live && <span className="absolute inline-flex size-full animate-ping rounded-full bg-emerald-500/60" />}
        <span className={cn("relative inline-flex size-2 rounded-full", live ? "bg-emerald-500" : "bg-muted-foreground/40")} />
      </span>
      {label}
    </div>
  )
}

export default function App() {
  const session = useTutorSession()
  const { error, dismissError } = session

  useEffect(() => {
    if (!error) return
    toast.error(error)
    dismissError()
  }, [error, dismissError])

  const activities = session.items.length

  return (
    <div className="flex h-dvh flex-col bg-background text-foreground">
      <header className="flex h-16 shrink-0 items-center gap-3 border-b bg-card px-4 lg:px-6">
        <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
          <GraduationCapIcon className="size-5" />
        </div>
        <div className="flex flex-col leading-tight">
          <h1 className="font-heading text-lg font-semibold tracking-tight">Voice Tutor</h1>
          <span className="hidden text-xs text-muted-foreground sm:inline">Interactive learning, one conversation at a time</span>
        </div>
        <div className="ml-auto flex items-center gap-3">
          {activities > 0 && (
            <span className="hidden text-xs text-muted-foreground md:inline">
              {activities} {activities === 1 ? "activity" : "activities"} this session
            </span>
          )}
          <SessionBadge session={session} />
        </div>
      </header>
      <main className="grid min-h-0 flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)_minmax(0,1fr)] lg:grid-cols-[400px_minmax(0,1fr)] lg:grid-rows-1">
        <TutorPanel session={session} />
        <section className="bg-workspace min-h-0 min-w-0" aria-label="Lesson workspace">
          <CanvasWorkspace session={session} />
        </section>
      </main>
    </div>
  )
}
