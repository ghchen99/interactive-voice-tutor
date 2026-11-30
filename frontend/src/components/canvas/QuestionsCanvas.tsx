import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MarkComment, MarkIndicator } from "@/components/canvas/MarkIndicator"
import { MathText } from "@/components/MathText"
import { Input } from "@/components/ui/input"
import { cn } from "@/lib/utils"

export function QuestionsCanvas({ item, response, onChange: send }: WidgetViewProps<"questions">) {
  const answers = response?.answers ?? {}
  const onChange = (next: Record<string, string>) => send({ answers: next })
  return (
    <ol className="space-y-5">
      {item.props.questions.map((question, index) => {
        const options = question.options ?? []
        const mark = item.feedback?.marks[question.id]
        const answer = answers[question.id] ?? ""
        const set = (value: string) => onChange({ ...answers, [question.id]: value })
        return (
          <li key={question.id} className="space-y-2">
            <div className="flex items-start gap-2">
              <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-medium">
                {index + 1}
              </span>
              <MathText text={question.prompt} className="flex-1 font-medium" />
              <MarkIndicator mark={mark} />
            </div>
            {options.length ? (
              <div role="radiogroup" className="ml-8 grid gap-2 sm:grid-cols-2">
                {options.map((option) => (
                  <button
                    key={option}
                    type="button"
                    role="radio"
                    aria-checked={answer === option}
                    onClick={() => set(option)}
                    className={cn(
                      "rounded-lg border px-3 py-2 text-left text-sm transition-colors hover:bg-muted",
                      answer === option && "border-primary bg-primary/5 ring-2 ring-primary/20",
                    )}
                  >
                    <MathText text={option} />
                  </button>
                ))}
              </div>
            ) : (
              <Input className="ml-8 w-[calc(100%-2rem)]" value={answer} onChange={(event) => set(event.target.value)} placeholder="Your answer" />
            )}
            <div className="ml-8">
              <MarkComment mark={mark} />
            </div>
          </li>
        )
      })}
    </ol>
  )
}
