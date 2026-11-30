import { lazy, type ComponentType } from "react"
import {
  ArrowDownUpIcon,
  BookOpenIcon,
  CalendarRangeIcon,
  ChartLineIcon,
  CodeIcon,
  LayoutGridIcon,
  Link2Icon,
  ListChecksIcon,
  MessageSquareTextIcon,
  NetworkIcon,
  PencilLineIcon,
  ShapesIcon,
  TableIcon,
  type LucideIcon,
} from "lucide-react"

import { CategoriseWidget, MatchWidget, OrderWidget } from "@/components/canvas/ArrangeWidgets"
import { CardWidget } from "@/components/canvas/CardWidget"
import { DiagramCanvas } from "@/components/canvas/DiagramCanvas"
import { FreeResponseWidget } from "@/components/canvas/FreeResponseWidget"
import { QuestionsCanvas } from "@/components/canvas/QuestionsCanvas"
import { TableCanvas } from "@/components/canvas/TableCanvas"
import { TimelineWidget } from "@/components/canvas/TimelineWidget"
import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { WorkingCanvas } from "@/components/canvas/WorkingCanvas"
import type { WidgetName } from "@/lib/protocol"

// Heavy libraries (CodeMirror + Pyodide, React Flow + ELK, Vega) load only when the tutor first uses them.
const CodeCanvas = lazy(() => import("@/components/canvas/CodeCanvas").then((m) => ({ default: m.CodeCanvas })))
const ConceptMapWidget = lazy(() => import("@/components/canvas/ConceptMapWidget").then((m) => ({ default: m.ConceptMapWidget })))
const ChartWidget = lazy(() => import("@/components/canvas/ChartWidget").then((m) => ({ default: m.ChartWidget })))

export interface WidgetDefinition<W extends WidgetName> {
  component: ComponentType<WidgetViewProps<W>>
  icon: LucideIcon
  hint: string
  /** Display-only widgets have nothing to submit. */
  interactive: boolean
}

/** One renderer per backend contract; TypeScript fails the build if a contract has no renderer. */
export const WIDGETS: { [W in WidgetName]: WidgetDefinition<W> } = {
  card: { component: CardWidget, icon: BookOpenIcon, hint: "Read this, then talk it through with the tutor.", interactive: false },
  working: { component: WorkingCanvas, icon: PencilLineIcon, hint: "Write one step per line. Press Enter for a new step.", interactive: true },
  free_response: { component: FreeResponseWidget, icon: MessageSquareTextIcon, hint: "Answer in your own words.", interactive: true },
  questions: { component: QuestionsCanvas, icon: ListChecksIcon, hint: "Answer each question.", interactive: true },
  table: { component: TableCanvas, icon: TableIcon, hint: "Fill in the blank cells.", interactive: true },
  order: { component: OrderWidget, icon: ArrowDownUpIcon, hint: "Drag the items into the right order.", interactive: true },
  categorise: { component: CategoriseWidget, icon: LayoutGridIcon, hint: "Choose a group for each item.", interactive: true },
  match: { component: MatchWidget, icon: Link2Icon, hint: "Match each item on the left with one on the right.", interactive: true },
  timeline: { component: TimelineWidget, icon: CalendarRangeIcon, hint: "Explore the timeline, or drag events into order.", interactive: true },
  concept_map: { component: ConceptMapWidget, icon: NetworkIcon, hint: "Follow the arrows and fill in any missing labels.", interactive: true },
  chart: { component: ChartWidget, icon: ChartLineIcon, hint: "Look for patterns, then tell the tutor what you notice.", interactive: false },
  diagram: { component: DiagramCanvas, icon: ShapesIcon, hint: "Look closely and fill in any missing labels.", interactive: true },
  code: { component: CodeCanvas, icon: CodeIcon, hint: "Edit the code, run it, then ask the tutor to check.", interactive: true },
}

export function getWidget(name: string): WidgetDefinition<WidgetName> | undefined {
  return (WIDGETS as Record<string, unknown>)[name] as WidgetDefinition<WidgetName> | undefined
}
