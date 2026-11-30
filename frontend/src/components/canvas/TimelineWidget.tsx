import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { SortableList } from "@/components/canvas/SortableList"
import { MathText } from "@/components/MathText"
import type { TimelineEvent } from "@/lib/protocol"
import { cn } from "@/lib/utils"

function niceStep(span: number) {
  const raw = span / 6
  const magnitude = 10 ** Math.floor(Math.log10(raw))
  return [1, 2, 5, 10].map((m) => m * magnitude).find((step) => step >= raw) ?? raw
}

function formatYear(year: number, era: boolean) {
  const value = Math.round(Math.abs(year) * 100) / 100
  if (year < 0) return `${value} BCE`
  return era ? `${value} CE` : `${value}`
}

/** Scaled timeline: a dot for events, a bar for periods, with a shared year axis. */
function ExploreTimeline({ events }: { events: TimelineEvent[] }) {
  const starts = events.map((e) => e.year ?? 0)
  const ends = events.map((e) => e.end_year ?? e.year ?? 0)
  let min = Math.min(...starts)
  let max = Math.max(...ends)
  if (min === max) {
    min -= 1
    max += 1
  }
  const step = niceStep(max - min)
  const axisMin = Math.floor(min / step) * step
  const axisMax = Math.ceil(max / step) * step
  const position = (year: number) => ((year - axisMin) / (axisMax - axisMin)) * 100
  const ticks: number[] = []
  for (let tick = axisMin; tick <= axisMax + step / 1000; tick += step) ticks.push(tick)
  const era = starts.some((year) => year < 0)

  return (
    <div className="space-y-1 overflow-x-auto">
      <div className="grid min-w-[36rem] grid-cols-[11rem_1fr] gap-x-3">
        <div />
        <div className="relative mb-2 h-5 border-b text-[11px] text-muted-foreground">
          {ticks.map((tick, index) => (
            <span
              key={tick}
              className={cn(
                "absolute whitespace-nowrap tabular-nums",
                index === 0 ? "" : index === ticks.length - 1 ? "-translate-x-full" : "-translate-x-1/2",
              )}
              style={{ left: `${position(tick)}%` }}
            >
              {formatYear(tick, era)}
            </span>
          ))}
        </div>
        {events.map((event) => {
          const start = position(event.year ?? 0)
          const end = event.end_year != null ? position(event.end_year) : null
          return (
            <div key={event.label} className="contents">
              <div className="py-1.5 pr-1 text-right">
                <MathText text={event.label} className="text-sm font-medium" />
                <p className="text-[11px] text-muted-foreground">{event.date_label}</p>
              </div>
              <div className="relative border-l border-dashed border-border/60">
                {ticks.map((tick) => (
                  <span key={tick} className="absolute inset-y-0 border-l border-border/40" style={{ left: `${position(tick)}%` }} />
                ))}
                {end != null ? (
                  <span
                    className="absolute top-1/2 h-3 -translate-y-1/2 rounded-full bg-sky-500/80"
                    style={{ left: `${start}%`, width: `${Math.max(end - start, 0.8)}%` }}
                    title={event.detail || event.date_label}
                  />
                ) : (
                  <span
                    className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-background bg-sky-500 shadow"
                    style={{ left: `${start}%` }}
                    title={event.detail || event.date_label}
                  />
                )}
              </div>
            </div>
          )
        })}
      </div>
      {events.some((e) => e.detail) && (
        <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
          {events
            .filter((e) => e.detail)
            .map((event) => (
              <div key={event.label} className="rounded-lg border bg-card px-3 py-2">
                <dt className="font-medium">
                  {event.label} <span className="font-normal text-muted-foreground">· {event.date_label}</span>
                </dt>
                <dd className="text-muted-foreground">
                  <MathText text={event.detail ?? ""} />
                </dd>
              </div>
            ))}
        </dl>
      )}
    </div>
  )
}

export function TimelineWidget({ item, response, onChange }: WidgetViewProps<"timeline">) {
  const { prompt, mode, events } = item.props
  return (
    <div className="space-y-4">
      {prompt && (
        <div className="rounded-lg bg-muted/60 px-4 py-3 text-base">
          <MathText text={prompt} />
        </div>
      )}
      {mode === "order" ? (
        <SortableList
          items={response?.order?.length ? response.order : events.map((e) => e.label)}
          onChange={(order) => onChange({ order })}
          marks={item.feedback?.marks}
          details={Object.fromEntries(events.filter((e) => e.detail).map((e) => [e.label, e.detail ?? ""]))}
          firstLabel="Earliest"
          lastLabel="Latest"
        />
      ) : (
        <ExploreTimeline events={events} />
      )}
    </div>
  )
}
