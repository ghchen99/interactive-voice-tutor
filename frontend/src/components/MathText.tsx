import katex from "katex"
import { useMemo } from "react"

import { cn } from "@/lib/utils"

function renderMath(source: string, displayMode = false): string | null {
  try {
    return katex.renderToString(source, { displayMode, throwOnError: true, trust: false, strict: "ignore" })
  } catch {
    return null
  }
}

/** Text with inline LaTeX between $...$ rendered by KaTeX. */
export function MathText({ text, className }: { text: string; className?: string }) {
  const parts = useMemo(() => text.split(/(\$[^$]+\$)/g).filter(Boolean), [text])
  return (
    <span className={className}>
      {parts.map((part, index) => {
        const html = part.startsWith("$") && part.endsWith("$") ? renderMath(part.slice(1, -1)) : null
        return html ? (
          <span key={index} dangerouslySetInnerHTML={{ __html: html }} />
        ) : (
          <span key={index}>{part}</span>
        )
      })}
    </span>
  )
}

/** Renders a typed working line such as "3x + 5 = 20" as maths when it parses. */
export function MathPreview({ source, className }: { source: string; className?: string }) {
  const html = useMemo(() => {
    const cleaned = source.replace(/\*/g, "\\times ").replace(/sqrt\(([^)]*)\)/g, "\\sqrt{$1}")
    return cleaned.trim() ? renderMath(cleaned) : null
  }, [source])
  if (!html) return null
  return <span className={cn("text-muted-foreground", className)} dangerouslySetInnerHTML={{ __html: html }} />
}
