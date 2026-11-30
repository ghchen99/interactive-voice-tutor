import { LoaderCircleIcon, MicIcon, MicOffIcon, PhoneOffIcon, SendIcon, SparklesIcon } from "lucide-react"
import { useEffect, useRef, useState, type FormEvent } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import type { SessionStatus, TutorSession } from "@/hooks/useTutorSession"
import { cn } from "@/lib/utils"

const STATUS_LABELS: Record<SessionStatus, string> = {
  idle: "Not connected",
  connecting: "Connecting…",
  listening: "Listening",
  thinking: "Thinking…",
  speaking: "Speaking",
}

function VoiceOrb({ session }: { session: TutorSession }) {
  const ring = useRef<HTMLDivElement>(null)
  const { onMicLevel, status, muted } = session

  useEffect(
    () =>
      onMicLevel((level) => {
        if (ring.current) ring.current.style.transform = `scale(${1 + Math.min(level * 2.5, 0.6)})`
      }),
    [onMicLevel],
  )

  return (
    <div className="relative flex size-28 items-center justify-center">
      <div
        ref={ring}
        className={cn(
          "absolute inset-2 rounded-full bg-gradient-to-br from-indigo-400/30 to-fuchsia-400/30 blur-md transition-transform duration-100",
          (status !== "listening" || muted) && "opacity-0",
        )}
      />
      <div
        className={cn(
          "absolute inset-0 rounded-full border border-indigo-500/20",
          status === "speaking" && "animate-ping [animation-duration:2s]",
        )}
      />
      <div
        className={cn(
          "relative flex size-20 items-center justify-center rounded-full bg-gradient-to-br shadow-lg transition-all duration-500",
          status === "idle" ? "from-zinc-300 to-zinc-400 dark:from-zinc-700 dark:to-zinc-800" : "from-indigo-500 to-fuchsia-500",
          status === "thinking" && "animate-pulse",
        )}
      >
        {status === "connecting" || status === "thinking" ? (
          <LoaderCircleIcon className="size-7 animate-spin text-white" />
        ) : (
          <SparklesIcon className="size-7 text-white" />
        )}
      </div>
    </div>
  )
}

export function TutorPanel({ session }: { session: TutorSession }) {
  const [draft, setDraft] = useState("")
  const bottom = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" })
  }, [session.transcript, session.partial])

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!draft.trim()) return
    session.sendText(draft.trim())
    setDraft("")
  }

  return (
    <aside className="flex h-full min-h-0 min-w-0 flex-col border-r bg-sidebar">
      <div className="flex flex-col items-center gap-3 border-b px-6 py-6">
        <VoiceOrb session={session} />
        <p className="text-sm font-medium" aria-live="polite">
          {session.muted && session.connected ? "Muted" : STATUS_LABELS[session.status]}
        </p>
        <div className="flex gap-2">
          {session.status === "idle" ? (
            <Button size="lg" className="rounded-full px-6" onClick={() => void session.start()}>
              <MicIcon />
              Start lesson
            </Button>
          ) : (
            <>
              <Button
                variant={session.muted ? "default" : "outline"}
                size="icon-lg"
                className="rounded-full"
                onClick={session.toggleMute}
                disabled={!session.micAvailable || !session.connected}
                aria-label={session.muted ? "Unmute microphone" : "Mute microphone"}
              >
                {session.muted ? <MicOffIcon /> : <MicIcon />}
              </Button>
              <Button variant="destructive" size="icon-lg" className="rounded-full" onClick={session.stop} aria-label="End lesson">
                <PhoneOffIcon />
              </Button>
            </>
          )}
        </div>
        <p className="text-center text-xs text-muted-foreground">
          {session.connected ? "Headphones help stop the tutor hearing itself." : "AI tutor · not a human teacher"}
        </p>
      </div>

      <ScrollArea className="min-h-0 flex-1">
        <div className="space-y-3 p-4">
          {session.transcript.length === 0 && (
            <p className="py-8 text-center text-sm text-muted-foreground">Start the lesson and say hello, or type below.</p>
          )}
          {session.transcript.map((entry) =>
            entry.role === "system" ? (
              <p key={entry.id} className="text-center text-xs text-muted-foreground">
                {entry.text}
              </p>
            ) : (
              <div key={entry.id} className={cn("flex", entry.role === "student" && "justify-end")}>
                <p
                  className={cn(
                    "max-w-[85%] rounded-2xl px-3.5 py-2 text-sm leading-relaxed animate-in fade-in slide-in-from-bottom-1",
                    entry.role === "student"
                      ? "rounded-br-md bg-primary text-primary-foreground"
                      : "rounded-bl-md bg-card shadow-xs ring-1 ring-border",
                  )}
                >
                  {entry.text}
                </p>
              </div>
            ),
          )}
          {session.partial && (
            <div className="flex justify-end">
              <p className="max-w-[85%] rounded-2xl rounded-br-md border border-dashed px-3.5 py-2 text-sm italic text-muted-foreground">
                {session.partial}
              </p>
            </div>
          )}
          <div ref={bottom} />
        </div>
      </ScrollArea>

      <form onSubmit={submit} className="flex gap-2 border-t p-3">
        <Input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder={session.connected ? "Type to the tutor…" : "Start the lesson to chat"}
          disabled={!session.connected}
          aria-label="Message the tutor"
        />
        <Button type="submit" size="icon" disabled={!session.connected || !draft.trim()} aria-label="Send">
          <SendIcon />
        </Button>
      </form>
    </aside>
  )
}
