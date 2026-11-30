import type { CodeTest, TestResult } from "@/lib/protocol"

export interface RunResult {
  stdout: string
  stderr: string
  tests: TestResult[]
}

const TIMEOUT_MS = 15_000

let worker: Worker | null = null
let nextId = 0

function getWorker() {
  worker ??= new Worker("/pyodide-worker.mjs", { type: "module" })
  return worker
}

/** Runs Python in a Pyodide web worker; a stuck program is stopped by restarting the worker. */
export function runPython(code: string, tests: CodeTest[]): Promise<RunResult> {
  const id = ++nextId
  const current = getWorker()
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      current.terminate()
      worker = null
      resolve({
        stdout: "",
        stderr: `Stopped after ${TIMEOUT_MS / 1000} seconds. Is there an infinite loop?`,
        tests: tests.map((t) => ({ name: t.name, passed: false, message: "Timed out" })),
      })
    }, TIMEOUT_MS)
    const onMessage = (event: MessageEvent<RunResult & { id: number }>) => {
      if (event.data.id !== id) return
      clearTimeout(timer)
      current.removeEventListener("message", onMessage)
      const { stdout, stderr, tests: results } = event.data
      resolve({ stdout, stderr, tests: results })
    }
    current.addEventListener("message", onMessage)
    current.postMessage({ id, code, tests })
  })
}

/** Starts downloading Pyodide before the student first presses Run. */
export function warmUpPython() {
  getWorker()
}
