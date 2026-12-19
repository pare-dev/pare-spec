# Testing Contract

Every `pare-*` checker is a last-line-of-defense tool. Unit tests that merely mirror implementation details are insufficient; the test suite must independently verify correctness, determinism, parity, mutation resilience, bounded resource usage, and self-compliance.

## Explicit Assertions

Tests MUST assert diagnostics explicitly—checking `rule_id`, `severity`, `fingerprint`, and `message` (or key diagnostic fields) directly in test code.

- **No blind snapshot blessing:** Do not use `.snap`, `.stderr`, or golden-output files that can be auto-updated with a single flag. Every expected diagnostic change must be an intentional, reviewable edit in test code.
- **Negative and positive fixtures:** Every rule must test both minimal failing fixtures and minimal passing fixtures (including edge cases where flagship linters pass).

## Meta and Conformance Tests

Each repository MUST include automated meta-tests and conformance tests enforcing family-wide invariants:

- **Zero non-stdlib imports in core `src`:** Core checker packages must import only the host language's standard library (except where explicitly documented in `spec/ASSUMPTIONS.md`, such as opt-in adapter hooks that degrade cleanly when absent).
- **Zero coverage bypasses in `src`:** Forbid `# pragma: no cover` or language-equivalent coverage exclusions inside core `src`.
- **Rule ID and metadata parity:** Verify that rule IDs, versions, capabilities, and CLI/config metadata stay in exact parity across manifests (`pyproject.toml`, `go.mod`, `Cargo.toml`, `package.json`, `.spec-sync.toml`), docs, changelogs, and `pare-spec`.
- **Conformance fixtures:** Verify language-agnostic good/bad fixtures from `conformance/` in each child repo's native `tests/conformance/` suite.
- **Optional-dependency fallback isolation:** Any tool supporting an optional external backend (such as `sqlglot` in `pare-sql`) MUST test both paths deterministically—with the optional backend present and with it isolated/absent—to guarantee clean degradation without implicit environment assumptions.

## Mutation Testing

Critical decision logic in every checker MUST achieve a **100% mutation kill rate** on targeted operators:
- Equality and inequality flips (`==` / `!=`)
- Boolean connector swaps (`&&` / `||`, `and` / `or`)
- Comparison operator flips (`<`, `<=`, `>`, `>=`)
- Removed `else` branches and negated guard conditions

Language implementation notes:
- **Python (`pare-py`):** Mutates AST nodes in memory and reconstructs source with `ast.unparse`.
- **Go (`pare-go`):** Go has no `ast.unparse`; the mutation harness mutates `go/ast` nodes and renders Go source using `go/format` / `go/printer`.

## Memory and Scale Suite

Scale and memory tests are **correctness tests**, not optional benchmarks, and are required before merge:

- **Memory leak check:** Repeated runs across a synthetic repository (e.g., 250 modules) must stay within bounded memory growth.
- **Large DAG:** Cross-module import graph analysis on a large repository (e.g., 300 modules) must complete within strict time and memory bounds.
- **Clone burst:** Cross-file deduplication on a high-duplication fixture (e.g., 200 modules) must trigger the burst circuit-breaker cleanly without quadratic blowup.
- **Coverage masking:** Static platform-guard evaluation across multi-file fixtures (e.g., 40 files) must remain fast and deterministic.
- **Junk-directory pruning:** Repositories containing large `.venv`, `node_modules`, `vendor`, `target`, or `.git` trees must prune them before walking/parsing so they do not affect runtime or diagnostics.

## Branch Coverage and Dogfood Gate

- **100% branch coverage on the checker:** CI MUST enforce 100% branch coverage on the checker's own source code (using native branch coverage or the language's branch-coverage producer). For Rust (`pare-rs`), `cargo llvm-cov --branch` requires `+nightly` (`-Z coverage-options=branch`), so Rust repos should keep `stable` for `fmt`/`clippy`/`test` and invoke `cargo +nightly llvm-cov --branch` for branch-coverage gating.
- **Dogfood `0/0/0` gate:** When a tool is implemented in its own target language (e.g., `pare-py`, `pare-go`, `pare-rs`, `pare-ts`, `pare-lean`), its `make check` MUST end by running `pare-<lang> check` against itself and passing with **`0` errors, `0` strong warnings, and `0` weak warnings**. For tools implemented in a host language (e.g., `pare-sql` written in Python, since SQL cannot dogfood itself), `make check` MUST enforce the `0/0/0` gate on the implementation using the host language's checker (e.g., `pare-py check`) alongside `pare-sql check` on its SQL fixture corpus.

Example `pare-go` `make check` pipeline:
1. `gofmt -l .` + `go vet ./...` + `staticcheck ./...` (with `staticcheck.conf` setting `checks = ["inherit", "QF*"]`) + `gopls check` as the Go lint baseline equivalent
2. `go test -v -cover ./...` (enforcing `100.0% of statements`) + `pare-go-cover -o coverage.json ./...` + `pare-go check --coverage-only --coverage coverage.json --line-floor 100 --branch-floor 100 --show-missing` (100% branch coverage gate)
3. Mutation test harness (`go/ast` + `go/format` / `go/printer`)
4. Meta-tests, conformance suite, and memory/scale test suite
5. `pare-go check --fail-on-warn` dogfood gate (`0/0/0`)
