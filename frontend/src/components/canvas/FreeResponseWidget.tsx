import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MarkComment, MarkIndicator } from "@/components/canvas/MarkIndicator"
import { MathText } from "@/components/MathText"
import { Textarea } from "@/components/ui/textarea"

export function FreeResponseWidget({ item, response, onChange }: WidgetViewProps<"free_response">) {
  const text = response?.text ?? ""
  const words = text.trim() ? text.trim().split(/\s+/).length : 0
  const mark = item.feedback?.marks.answer
  return (
    <div className="space-y-3">
      <div className="flex items-start gap-2 rounded-lg bg-muted/60 px-4 py-3 text-base">
        <MathText text={item.props.prompt} className="flex-1" />
        <MarkIndicator mark={mark} />
      </div>
      <Textarea
        value={text}
        onChange={(event) => onChange({ text: event.target.value })}
        placeholder="Write your answer in your own words…"
        className="min-h-40 text-[15px] leading-relaxed"
      />
      <div className="flex items-center justify-between gap-3">
        <MarkComment mark={mark} />
        <span className="ml-auto text-xs tabular-nums text-muted-foreground">{words} words</span>
      </div>
    </div>
  )
}
