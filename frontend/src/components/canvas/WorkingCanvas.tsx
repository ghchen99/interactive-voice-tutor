import { PlusIcon, Trash2Icon } from "lucide-react"
import { useRef } from "react"

import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MarkComment, MarkIndicator } from "@/components/canvas/MarkIndicator"
import { MathPreview, MathText } from "@/components/MathText"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

/** One line per step; marks target `line-<n>` counting non-empty lines like the backend. */
export function WorkingCanvas({ item, response, onChange: send }: WidgetViewProps<"working">) {
  const lines = response?.lines ?? []
  const onChange = (next: string[]) => send({ lines: next })
  const inputs = useRef<(HTMLInputElement | null)[]>([])
  const rows = lines.length ? lines : [""]
  const stepNumbers = rows.reduce<(number | null)[]>((steps, line) => {
    const previous = steps.findLast((step) => step !== null) ?? 0
    return [...steps, line.trim() ? previous + 1 : null]
  }, [])

  const update = (index: number, value: string) => onChange(rows.map((line, i) => (i === index ? value : line)))
  const insertAfter = (index: number) => {
    onChange([...rows.slice(0, index + 1), "", ...rows.slice(index + 1)])
    requestAnimationFrame(() => inputs.current[index + 1]?.focus())
  }
  const remove = (index: number) => onChange(rows.filter((_, i) => i !== index))

  return (
    <div className="space-y-4">
      <div className="rounded-lg bg-muted/60 px-4 py-3 text-base">
        <MathText text={item.props.prompt} />
      </div>
      <ol className="space-y-2">
        {rows.map((line, index) => {
          const step = stepNumbers[index]
          const mark = step ? item.feedback?.marks[`line-${step}`] : undefined
          return (
            <li key={index} className="group space-y-1">
              <div className="flex items-center gap-2">
                <span className="w-6 text-right text-xs tabular-nums text-muted-foreground">{index + 1}</span>
                <Input
                  ref={(el) => {
                    inputs.current[index] = el
                  }}
                  value={line}
                  placeholder={index === 0 ? "Write your first step, e.g. 3x + 5 - 5 = 20 - 5" : "Next step"}
                  className="font-mono"
                  onChange={(event) => update(index, event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault()
                      insertAfter(index)
                    } else if (event.key === "Backspace" && !line && rows.length > 1) {
                      event.preventDefault()
                      remove(index)
                      requestAnimationFrame(() => inputs.current[Math.max(0, index - 1)]?.focus())
                    }
                  }}
                />
                <MarkIndicator mark={mark} />
                <Button
                  variant="ghost"
                  size="icon"
                  className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
                  onClick={() => remove(index)}
                  disabled={rows.length === 1}
                  aria-label="Remove step"
                >
                  <Trash2Icon />
                </Button>
              </div>
              <div className="ml-8 flex flex-col gap-1">
                <MathPreview source={line} className="text-sm" />
                <MarkComment mark={mark} />
              </div>
            </li>
          )
        })}
      </ol>
      <Button variant="outline" size="sm" onClick={() => insertAfter(rows.length - 1)}>
        <PlusIcon />
        Add step
      </Button>
    </div>
  )
}
