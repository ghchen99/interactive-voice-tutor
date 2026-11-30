import {
  BaseEdge,
  Controls,
  EdgeLabelRenderer,
  getBezierPath,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type EdgeProps,
  type Node,
  type NodeProps,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import ELK from "elkjs/lib/elk.bundled.js"
import { createContext, useContext, useEffect, useMemo, useState } from "react"

import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MarkIndicator } from "@/components/canvas/MarkIndicator"
import { MathText } from "@/components/MathText"
import type { ConceptMapProps, Mark } from "@/lib/protocol"
import { cn } from "@/lib/utils"

const elk = new ELK()
const NODE_HEIGHT = 46
const GROUP_STYLES = [
  "border-sky-500/50 bg-sky-500/10",
  "border-emerald-500/50 bg-emerald-500/10",
  "border-amber-500/50 bg-amber-500/10",
  "border-violet-500/50 bg-violet-500/10",
  "border-rose-500/50 bg-rose-500/10",
]

/** Student input and marks shared with custom nodes and edges without rebuilding the graph on every keystroke. */
interface SlotContextValue {
  labels: Record<string, string>
  marks: Record<string, Mark>
  setLabel: (id: string, value: string) => void
}
const SlotContext = createContext<SlotContextValue>({ labels: {}, marks: {}, setLabel: () => {} })

function SlotInput({ id, placeholder }: { id: string; placeholder: string }) {
  const { labels, marks, setLabel } = useContext(SlotContext)
  return (
    <span className="flex items-center gap-1">
      <input
        value={labels[id] ?? ""}
        onChange={(event) => setLabel(id, event.target.value)}
        placeholder={placeholder}
        aria-label={`Label for ${id}`}
        className="nodrag nopan h-7 w-32 rounded-md border border-dashed border-[var(--diagram-accent)] bg-background px-2 text-center text-xs outline-none focus:border-solid focus:ring-2 focus:ring-[var(--diagram-accent)]/30"
      />
      <MarkIndicator mark={marks[id]} className="size-5" />
    </span>
  )
}

type ConceptNodeData = { label: string | null; groupStyle: string; vertical: boolean }

function ConceptNode({ id, data }: NodeProps<Node<ConceptNodeData>>) {
  const [target, source] = data.vertical ? [Position.Top, Position.Bottom] : [Position.Left, Position.Right]
  return (
    <div className={cn("flex h-full items-center justify-center rounded-xl border-2 px-3 text-center text-sm font-medium shadow-sm", data.groupStyle)}>
      <Handle type="target" position={target} className="!opacity-0" isConnectable={false} />
      {data.label != null ? <MathText text={data.label} /> : <SlotInput id={id} placeholder="?" />}
      <Handle type="source" position={source} className="!opacity-0" isConnectable={false} />
    </div>
  )
}

type ConceptEdgeData = { label: string | null; slot: boolean }

function ConceptEdge({ id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, markerEnd, data }: EdgeProps<Edge<ConceptEdgeData>>) {
  const [path, labelX, labelY] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition })
  return (
    <>
      <BaseEdge id={id} path={path} markerEnd={markerEnd} style={{ strokeWidth: 1.5 }} />
      {(data?.label || data?.slot) && (
        <EdgeLabelRenderer>
          <div
            className="nodrag nopan absolute rounded-md bg-background/95 px-1.5 py-0.5 text-xs text-muted-foreground shadow-sm"
            style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`, pointerEvents: "all" }}
          >
            {data.slot ? <SlotInput id={id} placeholder="relationship?" /> : data.label}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}

const nodeTypes = { concept: ConceptNode }
const edgeTypes = { concept: ConceptEdge }

function nodeWidth(label: string | null | undefined) {
  return label == null ? 190 : Math.min(220, Math.max(110, label.length * 7.5 + 36))
}

function groupStyle(group: string | undefined, groups: string[]) {
  if (!group) return "border-border bg-card"
  return GROUP_STYLES[groups.indexOf(group) % GROUP_STYLES.length]
}

/** ELK places the nodes, so the model only describes what connects to what. */
async function layout(props: ConceptMapProps): Promise<Node<ConceptNodeData>[]> {
  const vertical = props.direction === "down"
  const graph = await elk.layout({
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": vertical ? "DOWN" : "RIGHT",
      "elk.spacing.nodeNode": "36",
      "elk.layered.spacing.nodeNodeBetweenLayers": "70",
      "elk.layered.nodePlacement.strategy": "BRANDES_KOEPF",
    },
    children: props.nodes.map((node) => ({ id: node.id, width: nodeWidth(node.label), height: NODE_HEIGHT })),
    edges: props.edges.map((edge) => ({ id: edge.id, sources: [edge.source], targets: [edge.target] })),
  })
  const groups = [...new Set(props.nodes.map((node) => node.group).filter((g): g is string => !!g))]
  return props.nodes.map((node) => {
    const placed = graph.children?.find((child) => child.id === node.id)
    return {
      id: node.id,
      type: "concept",
      position: { x: placed?.x ?? 0, y: placed?.y ?? 0 },
      style: { width: nodeWidth(node.label), height: NODE_HEIGHT },
      data: { label: node.label ?? null, groupStyle: groupStyle(node.group, groups), vertical },
      draggable: false,
      connectable: false,
    }
  })
}

export function ConceptMapWidget({ item, response, onChange }: WidgetViewProps<"concept_map">) {
  const [nodes, setNodes] = useState<Node<ConceptNodeData>[] | null>(null)
  const labels = useMemo(() => response?.labels ?? {}, [response?.labels])

  useEffect(() => {
    let cancelled = false
    void layout(item.props).then((placed) => {
      if (!cancelled) setNodes(placed)
    })
    return () => {
      cancelled = true
    }
  }, [item.props])

  const edges = useMemo<Edge<ConceptEdgeData>[]>(
    () =>
      item.props.edges.map((edge) => ({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        type: "concept",
        markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18 },
        data: { label: edge.label ?? null, slot: !!edge.slot },
      })),
    [item.props.edges],
  )

  const context = useMemo<SlotContextValue>(
    () => ({
      labels,
      marks: item.feedback?.marks ?? {},
      setLabel: (id, value) => onChange({ labels: { ...labels, [id]: value } }),
    }),
    [labels, item.feedback, onChange],
  )

  return (
    <div className="space-y-3">
      {item.props.prompt && (
        <div className="rounded-lg bg-muted/60 px-4 py-3 text-base">
          <MathText text={item.props.prompt} />
        </div>
      )}
      <div className="h-[26rem] overflow-hidden rounded-lg border bg-[var(--diagram-background)]">
        {nodes ? (
          <SlotContext.Provider value={context}>
            <ReactFlow
              nodes={nodes}
              edges={edges}
              nodeTypes={nodeTypes}
              edgeTypes={edgeTypes}
              fitView
              fitViewOptions={{ padding: 0.15 }}
              nodesDraggable={false}
              nodesConnectable={false}
              elementsSelectable={false}
              zoomOnScroll={false}
              preventScrolling={false}
            >
              <Controls showInteractive={false} />
            </ReactFlow>
          </SlotContext.Provider>
        ) : (
          <p className="p-4 text-sm text-muted-foreground">Laying out…</p>
        )}
      </div>
      {(item.props.nodes.some((n) => n.label == null) || item.props.edges.some((e) => e.slot)) && (
        <p className="text-xs text-muted-foreground">Fill in each dashed box, then ask the tutor to check.</p>
      )}
    </div>
  )
}
