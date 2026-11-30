import { useEffect, useRef, useState } from "react"
import embed, { type VisualizationSpec } from "vega-embed"

import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MathText } from "@/components/MathText"

function themeConfig() {
  const css = getComputedStyle(document.documentElement)
  const colour = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback
  const ink = colour("--foreground", "#222")
  const muted = colour("--muted-foreground", "#666")
  const grid = colour("--border", "#ddd")
  return {
    background: "transparent",
    font: "inherit",
    view: { stroke: null },
    axis: { labelColor: muted, titleColor: ink, gridColor: grid, domainColor: grid, tickColor: grid, labelFontSize: 11, titleFontSize: 12 },
    legend: { labelColor: ink, titleColor: ink, orient: "bottom" },
    range: { category: ["#0ea5e9", "#f59e0b", "#10b981", "#8b5cf6", "#f43f5e", "#64748b"] },
  }
}

/** Renders the backend-built Vega-Lite spec; the model never writes Vega-Lite directly. */
export function ChartWidget({ item }: WidgetViewProps<"chart">) {
  const container = useRef<HTMLDivElement>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!container.current) return
    const spec = { ...item.props.spec, config: themeConfig() } as VisualizationSpec
    const result = embed(container.current, spec, { actions: false, renderer: "svg" })
    result.catch((reason: unknown) => setError(String(reason)))
    return () => {
      void result.then((view) => view.finalize()).catch(() => {})
    }
  }, [item.props.spec])

  return (
    <div className="space-y-3">
      {error ? (
        <p className="rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive">Could not draw this chart.</p>
      ) : (
        <div ref={container} className="w-full" />
      )}
      {item.props.caption && (
        <p className="text-sm text-muted-foreground">
          <MathText text={item.props.caption} />
        </p>
      )}
    </div>
  )
}
