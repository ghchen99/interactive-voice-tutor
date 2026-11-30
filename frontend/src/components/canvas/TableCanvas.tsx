import { MarkIndicator } from "@/components/canvas/MarkIndicator"
import { MathText } from "@/components/MathText"
import type { TableItem } from "@/lib/protocol"

interface Props {
  item: TableItem
  cells: Record<string, string>
  onChange: (cells: Record<string, string>) => void
}

/** Results table; blank cells are inputs keyed `r<row>c<col>` to match the backend. */
export function TableCanvas({ item, cells, onChange }: Props) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full text-sm">
        <thead className="bg-muted/60">
          <tr>
            {item.spec.columns.map((column) => (
              <th key={column} className="px-3 py-2 text-left font-medium">
                <MathText text={column} />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {item.spec.rows.map((row, r) => (
            <tr key={r} className="border-t">
              {row.map((value, c) => {
                const key = `r${r}c${c}`
                return (
                  <td key={key} className="px-3 py-1.5">
                    {value ? (
                      <MathText text={value} />
                    ) : (
                      <div className="flex items-center gap-1.5">
                        <input
                          value={cells[key] ?? ""}
                          onChange={(event) => onChange({ ...cells, [key]: event.target.value })}
                          aria-label={`${item.spec.columns[c] ?? "Cell"} row ${r + 1}`}
                          className="h-8 w-full min-w-20 rounded-md border border-dashed bg-background px-2 tabular-nums outline-none focus:border-solid focus:ring-2 focus:ring-ring/30"
                        />
                        <MarkIndicator mark={item.feedback?.marks[key]} />
                      </div>
                    )}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
