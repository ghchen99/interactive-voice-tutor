import {
  closestCenter,
  DndContext,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core"
import { arrayMove, SortableContext, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable"
import { CSS } from "@dnd-kit/utilities"
import { ChevronDownIcon, ChevronUpIcon, GripVerticalIcon } from "lucide-react"

import { MarkIndicator } from "@/components/canvas/MarkIndicator"
import { MathText } from "@/components/MathText"
import { Button } from "@/components/ui/button"
import type { Mark } from "@/lib/protocol"
import { cn } from "@/lib/utils"

interface RowProps {
  id: string
  index: number
  count: number
  detail?: string
  mark?: Mark
  onMove: (from: number, to: number) => void
}

function SortableRow({ id, index, count, detail, mark, onMove }: RowProps) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id })
  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={cn(
        "flex items-center gap-2 rounded-lg border bg-card px-2 py-2 text-sm shadow-xs",
        isDragging && "z-10 shadow-lg ring-2 ring-primary/30",
      )}
    >
      <button
        type="button"
        className="cursor-grab touch-none rounded p-1 text-muted-foreground hover:bg-muted active:cursor-grabbing"
        aria-label={`Drag ${id}`}
        {...attributes}
        {...listeners}
      >
        <GripVerticalIcon className="size-4" />
      </button>
      <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-medium tabular-nums">
        {index + 1}
      </span>
      <div className="min-w-0 flex-1">
        <MathText text={id} className="font-medium" />
        {detail && <p className="text-xs text-muted-foreground">{detail}</p>}
      </div>
      <MarkIndicator mark={mark} />
      <Button variant="ghost" size="icon" className="size-7" disabled={index === 0} onClick={() => onMove(index, index - 1)} aria-label={`Move ${id} up`}>
        <ChevronUpIcon />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        className="size-7"
        disabled={index === count - 1}
        onClick={() => onMove(index, index + 1)}
        aria-label={`Move ${id} down`}
      >
        <ChevronDownIcon />
      </Button>
    </li>
  )
}

interface Props {
  items: string[]
  onChange: (items: string[]) => void
  marks?: Record<string, Mark>
  details?: Record<string, string>
  firstLabel?: string
  lastLabel?: string
}

/** Drag (or use the arrow buttons / keyboard) to reorder unique text items. */
export function SortableList({ items, onChange, marks, details, firstLabel = "First", lastLabel = "Last" }: Props) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  )
  const move = (from: number, to: number) => onChange(arrayMove(items, from, to))
  const onDragEnd = ({ active, over }: DragEndEvent) => {
    if (over && active.id !== over.id) move(items.indexOf(String(active.id)), items.indexOf(String(over.id)))
  }
  return (
    <div className="space-y-1.5">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{firstLabel}</p>
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
        <SortableContext items={items} strategy={verticalListSortingStrategy}>
          <ol className="space-y-2">
            {items.map((item, index) => (
              <SortableRow key={item} id={item} index={index} count={items.length} detail={details?.[item]} mark={marks?.[item]} onMove={move} />
            ))}
          </ol>
        </SortableContext>
      </DndContext>
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{lastLabel}</p>
    </div>
  )
}
