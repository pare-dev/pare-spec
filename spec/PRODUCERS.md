# Pluggable Producers and Optional Backends

This specification defines the contract between `pare-*` checkers and optional external producers or parser backends.

## Checker and Producer Invariant

The split between checkers and producers is invariant across the entire `pare` family:

- **Checkers never run tests or builds:** A `pare-* check` invocation consumes static source files and pre-generated artifacts only. It never invokes `pytest`, `go test`, `cargo test`, or full-repo builds.
- **Producers are opt-in and emit artifacts:** A producer generates a deterministic artifact (such as a coverage report) and never emits `pare` diagnostics.
- **Clean degradation:** Missing producers or missing artifacts MUST cause the corresponding optional check to skip cleanly without failing `pare-* check`.

## Go Branch Coverage Producer

`pare-go-cover` is a separate, standalone, zero-config, deterministic, stdlib-only Go binary built strictly on Go's standard library (`go/ast`, `go/parser`, `go/token`, `go/format`, `go/printer`). It is **not** bundled inside `pare-go` core.

### Why a Separate Producer

Go's built-in `go test -coverprofile` measures **statement/block coverage only**, not branch coverage. To enforce true branch coverage (including the 100% branch coverage gate on `pare-go` itself) without pulling non-stdlib dependencies into `pare-go`, `pare-go-cover` instruments and reports Go branch outcomes as a standalone producer.

### Raw Branch Reporting Only

Just like `coverage.py`, `pare-go-cover` plainly exposes executed and missing lines and branches as observed during test execution:
- It performs **no** OS-specific, build-tag, or environment masking (`//go:build`, `// +build`, `GOOS`, `GOARCH`).
- It performs **no** floor enforcement and emits **no** `pare` diagnostics.
- All three-valued static masking and coverage floor enforcement belong exclusively to `pare-go` (the checker).

### Non-Destructive Instrumentation

`pare-go-cover` MUST never mutate the user's working source tree. Instrumentation MUST run via a temporary overlay (`go test -overlay`) or an isolated temporary workspace, leaving the repository clean whether the test run passes or fails.

### CLI and Exit Codes

- **Zero-config default:** `pare-go-cover [./...]` runs tests with branch instrumentation and writes `coverage.json` in the current working directory.
- **Output path:** `-o <path>` overrides the default `coverage.json` output path.
- **Optional coverprofile input:** `-coverprofile <path>` accepts an existing `go test -coverprofile` file when combining or enriching line data.
- **Exit codes:**
  - `0` — Artifact written successfully.
  - `1` — Underlying `go test` run failed.
  - `2` — Usage, configuration, or parse error.

### Artifact Format

The output artifact conforms to `schemas/pare-coverage.schema.json` and matches `coverage.py` JSON semantics:
- **Deterministic serialization:** POSIX-normalized relative file paths (`/` separators), sorted map keys, and sorted line/branch arrays.
- **`meta` block:** Records `producer`, `version`, `go_version`, `goos`, and `goarch`.
- **`files` mapping:** Maps each relative file path to `executed_lines`, `missing_lines`, `executed_branches`, and `missing_branches` (each branch represented as a `[from_line, to_line]` integer pair).

```json
{
  "meta": {
    "producer": "pare-go-cover",
    "version": "0.1.0",
    "go_version": "go1.24.0",
    "goos": "linux",
    "goarch": "amd64"
  },
  "files": {
    "pkg/example/foo.go": {
      "executed_lines": [10, 11, 12],
      "missing_lines": [15],
      "executed_branches": [[10, 11], [10, 15]],
      "missing_branches": [[15, 16]]
    }
  }
}
```

### Tracked Go Branch Points

`pare-go-cover` tracks branch outcomes for:
- `IfStmt` (including `if err != nil` and implicit `else` paths)
- `ForStmt` and `RangeStmt` (zero-iteration vs. body-entry paths)
- `SwitchStmt` and `TypeSwitchStmt` (each `case` and `default` / implicit fall-through)
- Short-circuit boolean expressions (`&&` and `||`)
- `SelectStmt` (each `case` and `default`)

### Checker Consumption and Branch Gate

When `coverage.json` is present, `pare-go` applies three-valued static masking (`//go:build`, legacy `// +build`, `runtime.GOOS`/`GOARCH` guards, and build-tag gated files) and enforces the configured branch floor (and `100%` branch coverage on `pare-go` itself in CI). When no artifact is present, `coverage/*` checks skip cleanly.

## SQL Optional Backend

Core `pare-sql` MUST remain self-sufficient with a lightweight built-in Python stdlib lexer/AST walker so basic structural checks (view/CTE DAGs, duplicate CTE/subquery detection, static `CASE`/`WHERE` fixture checks) require zero external dependencies.

- **Optional `sqlglot` backend:** For deep multi-dialect SQL AST parsing beyond the built-in stdlib walker, `pare-sql` may support an opt-in `sqlglot` adapter.
- **Clean degradation:** `sqlglot` is strictly optional, never a mandatory runtime dependency, and when absent `pare-sql` must fall back to its built-in stdlib walker (or skip dialect-specific deep checks) cleanly without error.

## Post-0.1.x Considerations

- **`coverage.json` staleness detection:** Detecting stale coverage artifacts relative to modified source files is deferred past `0.1.x`. Coverage producers stay minimal and are **not** required to emit per-file content hashes while `coverage.py` does not.
