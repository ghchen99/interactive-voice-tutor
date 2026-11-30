import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MarkComment, MarkIndicator } from "@/components/canvas/MarkIndicator"
import { SortableList } from "@/components/canvas/SortableList"
import { MathText } from "@/components/MathText"
import { cn } from "@/lib/utils"

function Prompt({ text }: { text: string }) {
  return text ? (
    <div className="rounded-lg bg-muted/60 px-4 py-3 text-base">
      <MathText text={text} />
    </div>
  ) : null
}

export function OrderWidget({ item, response, onChange }: WidgetViewProps<"order">) {
  return (
    <div className="space-y-4">
      <Prompt text={item.props.prompt} />
      <SortableList
        items={response?.order?.length ? response.order : item.props.items}
        onChange={(order) => onChange({ order })}
        marks={item.feedback?.marks}
        firstLabel={item.props.first_label}
        lastLabel={item.props.last_label}
      />
    </div>
  )
}

/** Click a group for each item; marks are keyed by item text like the backend. */
export function CategoriseWidget({ item, response, onChange }: WidgetViewProps<"categorise">) {
  const assignments = response?.assignments ?? {}
  return (
    <div className="space-y-4">
      <Prompt text={item.props.prompt} />
      <ul className="space-y-2">
        {item.props.items.map((entry) => {
          const mark = item.feedback?.marks[entry]
          return (
            <li key={entry} className="space-y-1 rounded-lg border bg-card px-3 py-2 shadow-xs">
              <div className="flex flex-wrap items-center gap-2">
                <MathText text={entry} className="min-w-32 flex-1 text-sm font-medium" />
                <div role="radiogroup" aria-label={`Group for ${entry}`} className="flex flex-wrap gap-1.5">
                  {item.props.categories.map((category) => {
                    const selected = assignments[entry] === category
                    return (
                      <button
                        key={category}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        onClick={() => onChange({ assignments: { ...assignments, [entry]: category } })}
                        className={cn(
                          "rounded-full border px-3 py-1 text-xs transition-colors hover:bg-muted",
                          selected && "border-primary bg-primary text-primary-foreground hover:bg-primary/90",
                        )}
                      >
                        {category}
                      </button>
                    )
                  })}
                </div>
                <MarkIndicator mark={mark} />
              </div>
              <MarkComment mark={mark} />
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function MatchWidget({ item, response, onChange }: WidgetViewProps<"match">) {
  const pairs = response?.pairs ?? {}
  const used = new Set(Object.values(pairs))
  return (
    <div className="space-y-4">
      <Prompt text={item.props.prompt} />
      <ul className="space-y-2">
        {item.props.left.map((left) => {
          const mark = item.feedback?.marks[left]
          return (
            <li key={left} className="grid items-center gap-2 rounded-lg border bg-card px-3 py-2 shadow-xs sm:grid-cols-[1fr_auto_1fr_auto]">
              <MathText text={left} className="text-sm font-medium" />
              <span className="hidden text-muted-foreground sm:block">→</span>
              <select
                value={pairs[left] ?? ""}
                onChange={(event) => onChange({ pairs: { ...pairs, [left]: event.target.value } })}
                aria-label={`Match for ${left}`}
                className="h-9 w-full rounded-md border bg-background px-2 text-sm outline-none focus:ring-2 focus:ring-ring/30"
              >
                <option value="">Choose…</option>
                {item.props.right.map((right) => (
                  <option key={right} value={right}>
                    {used.has(right) && pairs[left] !== right ? `${right} (used)` : right}
                  </option>
                ))}
              </select>
              <MarkIndicator mark={mark} />
            </li>
          )
        })}
      </ul>
    </div>
  )
}
