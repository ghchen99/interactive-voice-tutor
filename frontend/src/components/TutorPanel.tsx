import {
  AudioLinesIcon,
  GraduationCapIcon,
  HeadphonesIcon,
  LoaderCircleIcon,
  MessagesSquareIcon,
  MicIcon,
  MicOffIcon,
  PhoneOffIcon,
  SendHorizontalIcon,
} from "lucide-react"
import { useEffect, useRef, useState, type FormEvent } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import type { SessionStatus, TutorSession } from "@/hooks/useTutorSession"
import { cn } from "@/lib/utils"

const STATUS_LABELS: Record<SessionStatus, string> = {
  idle: "Ready when you are",
  connecting: "Connecting…",
  listening: "Listening",
  thinking: "Thinking…",
  speaking: "Speaking",
}

function VoiceIndicator({ session }: { session: TutorSession }) {
  const ring = useRef<HTMLDivElement>(null)
  const { onMicLevel, status, muted } = session

  useEffect(
    () =>
      onMicLevel((level) => {
        if (ring.current) ring.current.style.transform = `scale(${1 + Math.min(level * 2.5, 0.5)})`
      }),
    [onMicLevel],
  )

  const Icon =
    status === "connecting" || status === "thinking"
      ? LoaderCircleIcon
      : status === "speaking"
        ? AudioLinesIcon
        : status === "listening"
          ? muted
            ? MicOffIcon
            : MicIcon
          : GraduationCapIcon

  return (
    <div className="relative flex size-20 shrink-0 items-center justify-center">
      <div
        ref={ring}
        className={cn(
          "absolute inset-1 rounded-full bg-primary/20 blur-sm transition-transform duration-100",
          (status !== "listening" || muted) && "opacity-0",
        )}
      />
      <div
        className={cn(
          "absolute inset-0 rounded-full border-2 border-primary/25",
          status === "speaking" && "animate-ping [animation-duration:2s]",
        )}
      />
      <div
        className={cn(
          "relative flex size-16 items-center justify-center rounded-full shadow-md ring-4 ring-card transition-colors duration-500",
          status === "idle" ? "bg-muted text-muted-foreground" : "bg-primary text-primary-foreground",
          status === "thinking" && "animate-pulse",
        )}
      >
        <Icon className={cn("size-6", (status === "connecting" || status === "thinking") && "animate-spin")} />
      </div>
    </div>
  )
}

function TutorCard({ session }: { session: TutorSession }) {
  const label = session.muted && session.connected ? "Microphone muted" : STATUS_LABELS[session.status]
  return (
    <div className="border-b bg-card px-5 py-5">
      <div className="flex items-center gap-4">
        <VoiceIndicator session={session} />
        <div className="min-w-0 flex-1 space-y-1">
          <p className="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">Your tutor</p>
          <p className="font-heading text-lg leading-tight font-semibold" aria-live="polite">
            {label}
          </p>
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
            {session.connected ? (
              <>
                <HeadphonesIcon className="size-3.5" />
                Headphones stop the tutor hearing itself.
              </>
            ) : (
              "AI tutor · not a human teacher"
            )}
          </p>
        </div>
      </div>
      <div className="mt-4 flex gap-2">
        {session.status === "idle" ? (
          <Button size="lg" className="w-full" onClick={() => void session.start()}>
            <MicIcon />
            Start lesson
          </Button>
        ) : (
          <>
            <Button
              variant="outline"
              size="lg"
              className="flex-1"
              onClick={session.toggleMute}
              disabled={!session.micAvailable || !session.connected}
              aria-label={session.muted ? "Unmute microphone" : "Mute microphone"}
            >
              {session.muted ? <MicOffIcon /> : <MicIcon />}
              {session.muted ? "Unmute" : "Mute"}
            </Button>
            <Button variant="destructive" size="lg" className="flex-1" onClick={session.stop} aria-label="End lesson">
              <PhoneOffIcon />
              End lesson
            </Button>
          </>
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
      <TutorCard session={session} />

      <div className="flex items-center gap-2 px-5 pt-4 pb-2 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
        <MessagesSquareIcon className="size-3.5" />
        Conversation
      </div>

      <ScrollArea className="min-h-0 flex-1">
        <div className="space-y-4 px-5 pt-1 pb-4">
          {session.transcript.length === 0 && (
            <div className="rounded-xl border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">
              Start the lesson and say hello, or type a question below.
            </div>
          )}
          {session.transcript.map((entry) =>
            entry.role === "system" ? (
              <div key={entry.id} className="flex items-center gap-3 text-[11px] text-muted-foreground">
                <span className="h-px flex-1 bg-border" />
                {entry.text}
                <span className="h-px flex-1 bg-border" />
              </div>
            ) : entry.role === "tutor" ? (
              <div key={entry.id} className="flex gap-2.5 animate-in fade-in slide-in-from-bottom-1">
                <div className="mt-5 flex size-7 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
                  <GraduationCapIcon className="size-3.5" />
                </div>
                <div className="min-w-0 max-w-[85%] space-y-1">
                  <p className="text-[11px] font-medium text-muted-foreground">Tutor</p>
                  <p className="rounded-2xl rounded-tl-sm bg-card px-3.5 py-2 text-sm leading-relaxed shadow-xs ring-1 ring-border">
                    {entry.text}
                  </p>
                </div>
              </div>
            ) : (
              <div key={entry.id} className="flex justify-end animate-in fade-in slide-in-from-bottom-1">
                <div className="min-w-0 max-w-[85%] space-y-1 text-right">
                  <p className="text-[11px] font-medium text-muted-foreground">You</p>
                  <p className="rounded-2xl rounded-tr-sm bg-primary px-3.5 py-2 text-left text-sm leading-relaxed text-primary-foreground">
                    {entry.text}
                  </p>
                </div>
              </div>
            ),
          )}
          {session.partial && (
            <div className="flex justify-end">
              <p className="max-w-[85%] rounded-2xl rounded-tr-sm border border-dashed border-primary/30 bg-primary/5 px-3.5 py-2 text-sm italic text-muted-foreground">
                {session.partial}
              </p>
            </div>
          )}
          <div ref={bottom} />
        </div>
      </ScrollArea>

      <form onSubmit={submit} className="border-t bg-card p-3">
        <div className="flex items-center gap-2 rounded-xl border bg-background p-1 pl-1 shadow-xs focus-within:ring-2 focus-within:ring-ring/40">
          <Input
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={session.connected ? "Type a question or answer…" : "Start the lesson to chat"}
            disabled={!session.connected}
            aria-label="Message the tutor"
            className="border-0 bg-transparent shadow-none focus-visible:ring-0 disabled:bg-transparent dark:bg-transparent dark:disabled:bg-transparent"
          />
          <Button type="submit" size="icon" disabled={!session.connected || !draft.trim()} aria-label="Send">
            <SendHorizontalIcon />
          </Button>
        </div>
      </form>
    </aside>
  )
}
