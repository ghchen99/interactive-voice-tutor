import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MarkIndicator } from "@/components/canvas/MarkIndicator"
import type { SceneElement } from "@/lib/protocol"

const VIEW_WIDTH = 100
const VIEW_HEIGHT = 70

const THEME_COLOURS: Record<string, string> = {
  primary: "var(--diagram-primary)",
  accent: "var(--diagram-accent)",
  warning: "var(--diagram-warning)",
  success: "var(--diagram-success)",
  muted: "var(--diagram-muted)",
  grid: "var(--diagram-grid)",
  surface: "var(--diagram-surface)",
  none: "none",
}

/** Theme colour names map to CSS variables; plain CSS colour names and hex values pass through. */
function colour(value: string | null | undefined, fallback: string) {
  if (!value) return fallback
  if (value in THEME_COLOURS) return THEME_COLOURS[value]
  return /^[#a-zA-Z0-9(),.% -]+$/.test(value) ? value : fallback
}

function Shape({ element }: { element: SceneElement }) {
  const stroke = colour(element.stroke, "var(--diagram-ink)")
  const fill = colour(element.fill, "none")
  const common = {
    stroke,
    strokeWidth: element.stroke === "grid" ? 0.15 : 0.4,
    strokeDasharray: element.dashed ? "1.2 0.8" : undefined,
    vectorEffect: "non-scaling-stroke" as const,
  }
  const strokeWidthPx = element.stroke === "grid" ? 1 : 2
  switch (element.kind) {
    case "line":
    case "arrow":
      return (
        <g>
          <line
            x1={element.x}
            y1={element.y}
            x2={element.x2 ?? undefined}
            y2={element.y2 ?? undefined}
            {...common}
            strokeWidth={strokeWidthPx}
            markerEnd={element.kind === "arrow" ? "url(#arrowhead)" : undefined}
          />
          {element.kind === "arrow" && element.text && (
            <text x={(element.x2 ?? 0) + 1} y={(element.y2 ?? 0) - 1} fontSize={2.6} fill="var(--diagram-ink)">
              {element.text}
            </text>
          )}
        </g>
      )
    case "circle":
      return <circle cx={element.x} cy={element.y} r={element.r ?? 1} fill={colour(element.fill, "none")} {...common} strokeWidth={strokeWidthPx} />
    case "ellipse":
      return <ellipse cx={element.x} cy={element.y} rx={element.rx ?? 2} ry={element.ry ?? 1} fill={fill} {...common} strokeWidth={strokeWidthPx} />
    case "rect":
      return <rect x={element.x} y={element.y} width={element.width ?? 4} height={element.height ?? 4} rx={0.6} fill={fill} {...common} strokeWidth={strokeWidthPx} />
    case "polygon":
    case "polyline": {
      const points = (element.points ?? []).map(([x, y]) => `${x},${y}`).join(" ")
      return element.kind === "polygon" ? (
        <polygon points={points} fill={fill} {...common} strokeWidth={strokeWidthPx} strokeLinejoin="round" />
      ) : (
        <polyline points={points} fill="none" {...common} strokeWidth={2.5} strokeLinejoin="round" strokeLinecap="round" />
      )
    }
    case "text":
      return (
        <text
          x={element.x}
          y={element.y}
          fontSize={element.size ?? 2.6}
          textAnchor={element.anchor ?? "start"}
          fill={colour(element.fill, "var(--diagram-ink)")}
          dominantBaseline="middle"
        >
          {element.text}
        </text>
      )
    case "slot":
      return element.x2 != null && element.y2 != null ? (
        <g>
          <line x1={element.x} y1={element.y} x2={element.x2} y2={element.y2} stroke="var(--diagram-accent)" strokeWidth={1.5} vectorEffect="non-scaling-stroke" strokeDasharray="4 3" />
          <circle cx={element.x2} cy={element.y2} r={0.6} fill="var(--diagram-accent)" />
        </g>
      ) : null
  }
}

/** Deterministic SVG scene with HTML inputs over label slots, so students type rather than draw. */
export function DiagramCanvas({ item, response, onChange }: WidgetViewProps<"diagram">) {
  const labels = response?.labels ?? {}
  const slots = item.props.elements.filter((element) => element.kind === "slot" && element.id)
  return (
    <div className="space-y-3">
      <div
        className="relative w-full overflow-hidden rounded-lg border bg-[var(--diagram-background)]"
        style={{ aspectRatio: `${VIEW_WIDTH} / ${VIEW_HEIGHT}` }}
      >
        <svg viewBox={`0 0 ${VIEW_WIDTH} ${VIEW_HEIGHT}`} className="absolute inset-0 size-full" role="img" aria-label={item.props.description}>
          <defs>
            <marker id="arrowhead" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" fill="context-stroke" />
            </marker>
          </defs>
          {item.props.elements.map((element, index) => (
            <Shape key={index} element={element} />
          ))}
        </svg>
        {slots.map((slot) => {
          const mark = item.feedback?.marks[slot.id!]
          return (
            <div
              key={slot.id}
              className="absolute flex -translate-x-1/2 -translate-y-1/2 items-center gap-1"
              style={{ left: `${(slot.x / VIEW_WIDTH) * 100}%`, top: `${(slot.y / VIEW_HEIGHT) * 100}%` }}
            >
              <input
                value={labels[slot.id!] ?? ""}
                onChange={(event) => onChange({ labels: { ...labels, [slot.id!]: event.target.value } })}
                placeholder="label?"
                aria-label={`Label ${slot.id}`}
                className="h-7 w-28 rounded-md border border-dashed border-[var(--diagram-accent)] bg-background/95 px-2 text-center text-xs shadow-sm outline-none backdrop-blur focus:border-solid focus:ring-2 focus:ring-[var(--diagram-accent)]/30"
              />
              <MarkIndicator mark={mark} />
            </div>
          )
        })}
      </div>
      {slots.length > 0 && <p className="text-xs text-muted-foreground">Fill in each dashed label, then ask the tutor to check.</p>}
    </div>
  )
}
