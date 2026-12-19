# Assumptions & Positioning

This document records the foundational assumptions behind the `pare` family: where it sits in the developer toolchain, what failure modes it guards against, how each tool is built and tested, and where external tooling is permitted.

## Positioning

`pare` fills the deterministic test gap between heavy cloud or container-based CI platforms (e.g., SonarQube, CodeClimate) and nondeterministic AI code review.

It is defined by four properties:
- **Local:** Runs directly on a developer machine or basic CI runner with no server, daemon, or Docker container.
- **Cheap:** Executes in seconds on a laptop or standard CI runner.
- **Deterministic:** Same commit + same config = same output, every time.
- **Cross-module:** Operates on repository-wide structure—module DAGs, cross-file deduplication, and test-to-source graphs—rather than per-file micro-lints.

The target languages—**Python, Go, TypeScript, Rust, SQL, and Lean**—are chosen because AI coding agents generate high volumes of code and structural slop in them (near-duplicate helpers, hollow tests, silenced linters, duplicated CTEs, and `sorry` placeholders).

## Trust

`pare` is the last line of defense before merge and must be **provably not-wrong** rather than merely "mostly right."

- **Adversarial & high-volume assumption:** Codebases are assumed to receive high-volume AI-generated changes, including adversarial or shortcut-taking agents that inject suppressions (`//nolint`, `# noqa`, `// +build`, `@ts-ignore`, `#[allow]`, `sorry`) to silence strict CI.
- **Asymmetric error cost:** A false pass (silently letting structural rot or an unverified bypass through) is worse than a false positive. Where ambiguity exists, prefer surfacing a visible diagnostic or warning over silently dropping the check.

## Determinism

Every `pare-*` tool must produce byte-stable, reproducible results for a given commit and configuration:
- No randomness, wall-clock timestamps, network calls, LLM calls, or probabilistic scoring.
- No dependence on unstable map/set iteration order or filesystem traversal order; all inputs and diagnostics are canonically sorted.
- Only explicit platform parameters (`sys.platform`, `GOOS`, `GOARCH`, build tags, and explicit `[rules.coverage.env]` bindings) may vary behaviour, evaluated via three-valued static masking (`True`, `False`, `Unknown`) so unmodeled guards never silently drop enforcement.

## Execution

- **Local first, cheap CI second, cloud never required.** Every check must run identically on a developer laptop and in CI without external services.
- **Speed is a correctness property.** If a check is too slow to run on every edit or pre-commit, developers and agents will bypass it.
- **Zero-config out of the box.** Running `pare-<lang> check` with no config file must auto-discover roots, ignore junk directories, and produce useful results immediately.
- **Minimal static work.** Core checks rely on static AST/syntax inspection and pre-generated artifacts—never full builds or test-suite execution inside `check`.

## Codebase

Real-world repositories are messy. Every `pare-*` tool must handle them cleanly by default:
- **Junk & build directories:** Automatically skip `.venv`, `node_modules`, `vendor`, `.git`, `target`, `dist`, `__pycache__`, `.lake`, and VCS-ignored paths.
- **Platform-gated code:** Expect OS/architecture guards and conditional compilation directives (`sys.platform`, `//go:build`, `#[cfg(...)]`, `process.platform`).
- **Generated & vendored files:** Distinguish or allow clean exclusion of generated and vendored code without breaking cross-module analysis.
- **Suppression directives:** Expect linter, compiler, and proof suppressions across languages and surface them according to the Never-Silent Suppression Visibility Contract.

## Language Choice

- **Native stdlib parsers preferred:** Use each language's own standard-library or first-party parser/AST primitives whenever available (`ast`/`tokenize` in Python, `go/ast`/`go/parser` in Go, TypeScript Compiler API, Lean 4 frontend, etc.).
- **Idiomatic per-language implementation:** Each tool is implemented idiomatically in its target ecosystem rather than as a cross-language wrapper that shells out to foreign runtimes.

## Testing

Unit tests alone are insufficient and prone to "self-generated hell" (tests that only confirm a tool's own bugs):
- **No blind snapshot blessing:** Expected outputs must be verified against the spec and real-world fixtures, never auto-accepted without review.
- **100% branch coverage on checkers:** Each checker implementation itself requires 100% branch coverage.
- **Dogfood `0/0/0` gate:** Every `pare-*` repository must pass its own `check` with zero errors, zero strong warnings, and zero weak warnings (`0/0/0`).
- **Scale and memory tests are correctness tests:** Bounded time and memory on large repositories are enforced as part of the test suite, not treated as optional benchmarks.

## Family Contract

- **Checker vs. Producer split (invariant):** Checkers consume static source files and pre-generated artifacts and **never** run tests or full builds; producers generate artifacts (e.g., coverage profiles) and **never** emit `pare` diagnostics.
- **Spec is the contract:** Shared semantics (Rule IDs, config precedence, `[governance]` locks, inline directives, suppression visibility, exit codes, and output envelopes) live in `pare-spec` and are never forked locally in child repos.
- **Metadata parity:** Versions, capabilities, rule lists, and contract references must stay in parity across manifests, docs, changelogs, and `pare-spec`.

## External Tooling and Foreign Runtimes

Tools must stay within language-native tooling and zero built-in external dependencies as far as possible—following the spirit of `spec/ANTI-OBJECTIVES.md` rather than technicalities. Two bounded exceptions are permitted:

- **Ecosystem parser exception (no stdlib AST parser):** For compiled languages whose standard library does not ship a source parser (such as Rust), a tool may depend on the ecosystem's canonical pure-native parser crate (e.g., `syn` for `pare-rs`, plus minimal `serde`/`toml` if used for config/JSON) rather than forcing a brittle hand-rolled parser, while still compiling to a single standalone native binary with zero foreign runtimes.
- **Host-language exception (SQL):** Because SQL has no standalone host runtime or standard-library parser, `pare-sql` may use a chosen host language (Python) with a **lightweight built-in stdlib lexer/AST walker** so basic structural checks require zero external dependencies. Its baseline stdlib dialect defaults to `dialect = "ansi"`, covering common ANSI + Postgres/SQLite/DuckDB/Snowflake DDL/CTE/view syntax, with dialect-specific syntax delegated to the optional `sqlglot` backend.
- **Pluggable external producers and backends:** When a language's built-in tooling is insufficient (for example, Go lacking branch coverage in `go test -coverprofile`, or SQL needing deep multi-dialect AST parsing), external tools (such as `pare-go-cover` or an optional `sqlglot` backend) may plug in via a documented artifact or adapter contract. They are strictly opt-in, never required for basic functionality, and missing producers or artifacts must degrade or skip cleanly without failing.
