import { CheckIcon, CircleDotIcon, LightbulbIcon, XIcon } from "lucide-react"

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import type { Mark } from "@/lib/protocol"
import { cn } from "@/lib/utils"

const STYLES = {
  correct: { icon: CheckIcon, className: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400", label: "Correct" },
  incorrect: { icon: XIcon, className: "bg-rose-500/15 text-rose-600 dark:text-rose-400", label: "Not quite" },
  partial: { icon: CircleDotIcon, className: "bg-amber-500/15 text-amber-600 dark:text-amber-400", label: "Partly there" },
  hint: { icon: LightbulbIcon, className: "bg-sky-500/15 text-sky-600 dark:text-sky-400", label: "Hint" },
} as const

export function MarkIndicator({ mark, className }: { mark?: Mark; className?: string }) {
  if (!mark) return null
  const style = STYLES[mark.status]
  const badge = (
    <span
      className={cn(
        "inline-flex size-6 shrink-0 items-center justify-center rounded-full animate-in zoom-in-50",
        style.className,
        className,
      )}
      aria-label={`${style.label}${mark.comment ? `: ${mark.comment}` : ""}`}
    >
      <style.icon className="size-3.5" strokeWidth={3} />
    </span>
  )
  if (!mark.comment) return badge
  return (
    <Tooltip>
      <TooltipTrigger asChild>{badge}</TooltipTrigger>
      <TooltipContent className="max-w-64">{mark.comment}</TooltipContent>
    </Tooltip>
  )
}

export function MarkComment({ mark }: { mark?: Mark }) {
  if (!mark?.comment) return null
  return <p className={cn("rounded-md px-2 py-1 text-xs", STYLES[mark.status].className)}>{mark.comment}</p>
}
