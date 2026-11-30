import { GraduationCapIcon } from "lucide-react"
import { useEffect } from "react"
import { toast } from "sonner"

import { CanvasWorkspace } from "@/components/canvas/CanvasWorkspace"
import { TutorPanel } from "@/components/TutorPanel"
import { useTutorSession } from "@/hooks/useTutorSession"

export default function App() {
  const session = useTutorSession()
  const { error, dismissError } = session

  useEffect(() => {
    if (!error) return
    toast.error(error)
    dismissError()
  }, [error, dismissError])

  return (
    <div className="flex h-dvh flex-col bg-background text-foreground">
      <header className="flex h-14 shrink-0 items-center gap-2 border-b px-4">
        <div className="flex size-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-white">
          <GraduationCapIcon className="size-4" />
        </div>
        <h1 className="font-semibold tracking-tight">Voice Tutor</h1>
        <span className="ml-2 hidden text-sm text-muted-foreground sm:inline">Think it through, out loud.</span>
      </header>
      <main className="grid min-h-0 flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)_minmax(0,1fr)] lg:grid-cols-[380px_minmax(0,1fr)] lg:grid-rows-1">
        <TutorPanel session={session} />
        <section className="min-h-0 min-w-0 bg-muted/30" aria-label="Canvas">
          <CanvasWorkspace session={session} />
        </section>
      </main>
    </div>
  )
}
