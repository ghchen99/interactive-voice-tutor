import { Fragment } from "react"

import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MathText } from "@/components/MathText"
import { Badge } from "@/components/ui/badge"

function Inline({ text }: { text: string }) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={index} className="font-semibold text-foreground">
        <MathText text={part.slice(2, -2)} />
      </strong>
    ) : (
      <Fragment key={index}>
        <MathText text={part} />
      </Fragment>
    ),
  )
}

/** Paragraphs separated by blank lines, '- ' bullets, **bold** and $LaTeX$; nothing else is interpreted. */
export function RichText({ text }: { text: string }) {
  const blocks = text.split(/\n\s*\n/).map((block) => block.split("\n").filter((line) => line.trim()))
  return (
    <div className="space-y-3 leading-relaxed">
      {blocks.map((lines, index) =>
        lines.every((line) => /^\s*[-•]\s+/.test(line)) ? (
          <ul key={index} className="list-disc space-y-1 pl-5">
            {lines.map((line, i) => (
              <li key={i}>
                <Inline text={line.replace(/^\s*[-•]\s+/, "")} />
              </li>
            ))}
          </ul>
        ) : (
          <p key={index}>
            <Inline text={lines.join(" ")} />
          </p>
        ),
      )}
    </div>
  )
}

export function CardWidget({ item }: WidgetViewProps<"card">) {
  return (
    <div className="space-y-4 text-[15px]">
      <RichText text={item.props.body} />
      {!!item.props.key_points?.length && (
        <div className="flex flex-wrap gap-2">
          {item.props.key_points.map((point) => (
            <Badge key={point} variant="secondary" className="h-auto whitespace-normal py-1 text-left">
              <MathText text={point} />
            </Badge>
          ))}
        </div>
      )}
    </div>
  )
}
