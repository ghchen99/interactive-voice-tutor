import type { WidgetItem, WidgetName, WidgetResponse } from "@/lib/protocol"

/** Props every widget renderer receives; `onChange` sends structured work back to the tutor. */
export interface WidgetViewProps<W extends WidgetName> {
  item: WidgetItem<W>
  response: WidgetResponse<W> | undefined
  onChange: (response: WidgetResponse<W>) => void
}
