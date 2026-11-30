/* Runs student Python in the browser with Pyodide, isolated from the page in a module worker.
   Pyodide is served from this origin under /pyodide (see vite.config.ts). */
const indexURL = `${self.location.origin}/pyodide/`
const ready = import(`${indexURL}pyodide.mjs`).then(({ loadPyodide }) => loadPyodide({ indexURL }))

self.onmessage = async (event) => {
  const { id, code, tests } = event.data
  const pyodide = await ready
  let stdout = ""
  let stderr = ""
  pyodide.setStdout({ batched: (text) => (stdout += text + "\n") })
  pyodide.setStderr({ batched: (text) => (stderr += text + "\n") })
  pyodide.setStdin({ stdin: () => null })

  const namespace = pyodide.globals.get("dict")()
  const results = []
  let crashed = false
  try {
    await pyodide.loadPackagesFromImports(code)
    await pyodide.runPythonAsync(code, { globals: namespace })
  } catch (error) {
    crashed = true
    stderr += String(error.message || error)
  }
  for (const test of tests || []) {
    if (crashed) {
      results.push({ name: test.name, passed: false, message: "Code did not run" })
      continue
    }
    try {
      await pyodide.runPythonAsync(test.code, { globals: namespace })
      results.push({ name: test.name, passed: true })
    } catch (error) {
      const lines = String(error.message || error).trim().split("\n")
      results.push({ name: test.name, passed: false, message: lines[lines.length - 1] })
    }
  }
  namespace.destroy()
  self.postMessage({ id, stdout, stderr, tests: results })
}
