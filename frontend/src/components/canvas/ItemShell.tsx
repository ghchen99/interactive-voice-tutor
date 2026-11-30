import type { ReactNode } from "react"
import { SendIcon, SparklesIcon } from "lucide-react"

import { MathText } from "@/components/MathText"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import type { CanvasItem } from "@/lib/protocol"

const SUBJECT_STYLES: Record<CanvasItem["subject"], string> = {
  maths: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-300",
  physics: "bg-sky-500/10 text-sky-600 dark:text-sky-300",
  chemistry: "bg-amber-500/10 text-amber-700 dark:text-amber-300",
  biology: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  computing: "bg-violet-500/10 text-violet-600 dark:text-violet-300",
  general: "bg-muted text-muted-foreground",
}

interface ItemShellProps {
  item: CanvasItem
  description?: ReactNode
  canSubmit: boolean
  onSubmit: () => void
  children: ReactNode
}

export function ItemShell({ item, description, canSubmit, onSubmit, children }: ItemShellProps) {
  return (
    <Card className="animate-in fade-in slide-in-from-bottom-2 duration-300">
      <CardHeader>
        <CardTitle className="text-lg">
          <MathText text={item.title} />
        </CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        <CardAction>
          <Badge variant="secondary" className={`capitalize ${SUBJECT_STYLES[item.subject]}`}>
            {item.subject}
          </Badge>
        </CardAction>
      </CardHeader>
      {item.feedback?.summary && (
        <div className="mx-6 flex items-start gap-2 rounded-lg border border-sky-500/20 bg-sky-500/5 px-3 py-2 text-sm">
          <SparklesIcon className="mt-0.5 size-4 shrink-0 text-sky-500" />
          <MathText text={item.feedback.summary} />
        </div>
      )}
      <CardContent>{children}</CardContent>
      <CardFooter className="justify-end">
        <Button onClick={onSubmit} disabled={!canSubmit}>
          <SendIcon />
          Ask tutor to check
        </Button>
      </CardFooter>
    </Card>
  )
}
