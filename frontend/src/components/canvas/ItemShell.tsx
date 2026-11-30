import type { ReactNode } from "react"
import { SendIcon, SparklesIcon } from "lucide-react"

import { MathText } from "@/components/MathText"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import type { CanvasItem } from "@/lib/protocol"

interface ItemShellProps {
  item: CanvasItem
  description?: ReactNode
  interactive: boolean
  canSubmit: boolean
  onSubmit: () => void
  children: ReactNode
}

export function ItemShell({ item, description, interactive, canSubmit, onSubmit, children }: ItemShellProps) {
  return (
    <Card className="animate-in fade-in slide-in-from-bottom-2 duration-300">
      <CardHeader>
        <CardTitle className="text-lg">
          <MathText text={item.title} />
        </CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        {item.topic && (
          <CardAction>
            <Badge variant="secondary" className="max-w-48 truncate bg-primary/10 text-primary">
              {item.topic}
            </Badge>
          </CardAction>
        )}
      </CardHeader>
      {item.feedback?.summary && (
        <div className="mx-6 flex items-start gap-2 rounded-lg border border-sky-500/20 bg-sky-500/5 px-3 py-2 text-sm">
          <SparklesIcon className="mt-0.5 size-4 shrink-0 text-sky-500" />
          <MathText text={item.feedback.summary} />
        </div>
      )}
      <CardContent>{children}</CardContent>
      {interactive && (
        <CardFooter className="justify-end">
          <Button onClick={onSubmit} disabled={!canSubmit}>
            <SendIcon />
            Ask tutor to check
          </Button>
        </CardFooter>
      )}
    </Card>
  )
}
