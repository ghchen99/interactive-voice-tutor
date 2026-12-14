import type { ReactNode } from "react"
import { CheckCheckIcon, MessageCircleMoreIcon, type LucideIcon } from "lucide-react"

import { MathText } from "@/components/MathText"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import type { CanvasItem } from "@/lib/protocol"

interface ItemShellProps {
  item: CanvasItem
  icon?: LucideIcon
  description?: ReactNode
  interactive: boolean
  canSubmit: boolean
  onSubmit: () => void
  children: ReactNode
}

export function ItemShell({ item, icon: Icon, description, interactive, canSubmit, onSubmit, children }: ItemShellProps) {
  return (
    <Card className="mx-auto w-full     max-w-5xl gap-0 py-0 shadow-sm [--card-spacing:--spacing(6)] animate-in fade-in slide-in-from-bottom-2 duration-300">
          <CardHeader className="gap-1.5 border-b bg-muted/40 pt-6">
        <div className="flex items-start gap-3">
          {Icon && (
            <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Icon className="size-4.5" />
            </div>
          )}
          <div className="min-w-0 space-y-1">
            <CardTitle className="text-xl font-semibold tracking-tight">
              <MathText text={item.title} />
            </CardTitle>
            {description && <CardDescription>{description}</CardDescription>}
          </div>
        </div>
        {item.topic && (
          <CardAction>
            <Badge variant="outline" className="max-w-48 truncate border-highlight/50 bg-highlight/15 text-highlight-foreground">
              {item.topic}
            </Badge>
          </CardAction>
        )}
      </CardHeader>
      {item.feedback?.summary && (
        <div className="mx-6 mt-5 flex items-start gap-3 rounded-lg border-l-4 border-primary bg-primary/5 px-4 py-3 text-sm">
          <MessageCircleMoreIcon className="mt-0.5 size-4 shrink-0 text-primary" />
          <div className="space-y-0.5">
            <p className="text-[11px] font-semibold tracking-wider text-primary uppercase">Tutor feedback</p>
            <MathText text={item.feedback.summary} />
          </div>
        </div>
      )}
      <CardContent className="py-6">{children}</CardContent>
      {interactive && (
        <CardFooter className="justify-between gap-3 bg-muted/40">
          <p className="text-xs text-muted-foreground">
            {canSubmit ? "Finished? Your tutor will review your work." : "Start the lesson to have your work checked."}
          </p>
          <Button onClick={onSubmit} disabled={!canSubmit}>
            <CheckCheckIcon />
            Check my work
          </Button>
        </CardFooter>
      )}
    </Card>
  )
}
