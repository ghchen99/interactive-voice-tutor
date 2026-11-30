import { python } from "@codemirror/lang-python"
import CodeMirror from "@uiw/react-codemirror"
import { CheckCircle2Icon, LoaderCircleIcon, PlayIcon, TerminalIcon, XCircleIcon } from "lucide-react"
import { useEffect, useState } from "react"

import type { WidgetViewProps } from "@/components/canvas/widget-types"
import { MarkComment } from "@/components/canvas/MarkIndicator"
import { MathText } from "@/components/MathText"
import { Button } from "@/components/ui/button"
import { runPython, warmUpPython } from "@/lib/python-runner"

export function CodeCanvas({ item, response, onChange }: WidgetViewProps<"code">) {
  const [running, setRunning] = useState(false)
  const code = response?.code ?? item.props.starter_code
  const isDark = document.documentElement.classList.contains("dark")

  useEffect(() => {
    warmUpPython()
  }, [])

  const run = async () => {
    setRunning(true)
    try {
      const result = await runPython(code, item.props.tests)
      onChange({ code, ...result })
    } finally {
      setRunning(false)
    }
  }

  const hasRun = response?.stdout != null || response?.stderr != null
  return (
    <div className="space-y-4">
      <div className="rounded-lg bg-muted/60 px-4 py-3 text-sm">
        <MathText text={item.props.instructions} />
      </div>
      <div className="overflow-hidden rounded-lg border">
        <CodeMirror
          value={code}
          height="260px"
          theme={isDark ? "dark" : "light"}
          extensions={[python()]}
          basicSetup={{ tabSize: 4 }}
          onChange={(value) => onChange({ code: value })}
          onKeyDown={(event) => {
            if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
              event.preventDefault()
              void run()
            }
          }}
        />
      </div>
      <div className="flex items-center gap-3">
        <Button onClick={run} disabled={running} variant="secondary">
          {running ? <LoaderCircleIcon className="animate-spin" /> : <PlayIcon />}
          {running ? "Running…" : "Run"}
        </Button>
        <span className="text-xs text-muted-foreground">Ctrl + Enter · Python runs in your browser</span>
      </div>
      <MarkComment mark={item.feedback?.marks.code} />
      <div className="rounded-lg bg-zinc-950 p-3 font-mono text-xs text-zinc-100 shadow-inner">
        <div className="mb-2 flex items-center gap-2 text-zinc-400">
          <TerminalIcon className="size-3.5" /> Terminal
        </div>
        {!hasRun && <p className="text-zinc-500">Press Run to see your program's output.</p>}
        {response?.stdout && <pre className="whitespace-pre-wrap">{response.stdout}</pre>}
        {response?.stderr && <pre className="whitespace-pre-wrap text-rose-400">{response.stderr}</pre>}
        {hasRun && !response?.stdout && !response?.stderr && <p className="text-zinc-500">(no output)</p>}
      </div>
      {item.props.tests.length > 0 && (
        <ul className="grid gap-2 sm:grid-cols-2">
          {item.props.tests.map((test) => {
            const result = response?.tests?.find((r) => r.name === test.name)
            return (
              <li key={test.name} className="flex items-start gap-2 rounded-lg border px-3 py-2 text-sm">
                {result?.passed ? (
                  <CheckCircle2Icon className="mt-0.5 size-4 shrink-0 text-emerald-500" />
                ) : result ? (
                  <XCircleIcon className="mt-0.5 size-4 shrink-0 text-rose-500" />
                ) : (
                  <span className="mt-1 size-3 shrink-0 rounded-full border-2 border-muted-foreground/40" />
                )}
                <div className="min-w-0">
                  <p className="font-medium">{test.name}</p>
                  {result && !result.passed && result.message && (
                    <p className="truncate font-mono text-xs text-muted-foreground">{result.message}</p>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
