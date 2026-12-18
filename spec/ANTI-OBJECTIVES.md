# Anti-Objectives (Hard Guardrails)

These boundaries are **strict from v0.1**. Any rule proposal, PR, or child-tool feature that crosses one of these lines MUST be rejected—even if it would be easy to implement.

## 1. Non-Negotiable Red Lines

1. **No Formatting or Lexical Style.**
   Never check whitespace, indentation, line length, quote style, import sorting, or identifier casing.
2. **No Intra-File Micro-Lints Already Owned by Ecosystem Linters.**
   Never re-implement unused imports, shadowed builtins, mutable default arguments, or basic syntax lints.
3. **No Type Checking, Borrow Checking, or Kernel Re-Implementation.**
   Never build a parallel type inference engine or duplicate compiler diagnostics. Consume native ASTs, compiler metadata, or elaboration outputs only.
4. **Minimal-Work Principle (Avoid Full Build / Test Execution).**
   Do the least work possible to enforce an invariant. `check` MUST prefer static AST inspection and pre-generated artifacts (`coverage.json`, `.olean`, `coverprofile`) over invoking full test suites (`pytest`, `go test`, `cargo test`) or full-repo builds. Where compiler/elaboration work is unavoidable (e.g., in-memory elaboration of a target `.lean` file against cached `.olean`s), scope it to the minimal unit required. For languages analysed inside a forced foreign runtime, tools perform strictly static analysis (no live runtime, engine, or database connections/execution).
5. **No Nondeterminism or LLM-in-the-Loop Analysis.**
   Zero probabilistic scoring, zero API calls, zero embedded models. Given the same commit and config, output MUST be deterministic.
6. **No Foreign Runtime Tax or Heavy Infrastructure.**
   A Python user never installs Node/Rust; a Lean user never installs Python/Mathlib; a Go user never installs Docker or a background server. Every core tool runs as a standalone CLI in its target ecosystem's native runtime (or, for query languages without a standalone runtime, a single zero-dependency host runtime), with zero mandatory third-party packages or background services. Any external producer or backend is strictly opt-in via a documented artifact/adapter contract and must degrade cleanly when absent (see `spec/ASSUMPTIONS.md`).
7. **No Mandatory Configuration.**
   Every tool MUST run usefully with zero config files (`install && run`). Config exists strictly to tune sensible defaults or opt into stricter policies.
8. **No Unverified Destructive Rewrites.**
   Any `--fix` capability MUST either be verified against a deterministic oracle (e.g., Lean kernel re-elaboration) or remain strictly suggest-only.

## 2. Explicit "Owned Elsewhere" Boundary Matrix

| Ecosystem | Formatting & Style (Out of Scope) | Local Lints, Types, & Compiler Checks (Out of Scope) | Narrow Niche (In Scope — Candidate) |
| :--- | :--- | :--- | :--- |
| **Python (`pare-py`)** | `ruff format`, `black` | `ruff check`, `mypy`, `pyright`, `pytest` execution | Cross-module AST clones, runtime import DAG, test integrity, ad-hoc bypass audits, OS-aware coverage masking, cross-OS test safety |
| **Lean 4 (`pare-lean`)** | Lean formatter | Lean kernel, `Std.Linter` / `Batteries` linters | Axiom/`sorry` gates, vacuous signature checks, kernel-verified proof compression, cross-module lemma/tactic deduplication |
| **Go (`pare-go`)** | `gofmt`, `goimports` | `go vet`, `golangci-lint`, `staticcheck` | Cross-package AST clones, layered DAG budgets, test integrity, build-tag coverage masking |
| **Rust (`pare-rs`)** | `rustfmt` | `rustc`, `clippy` | Intra-crate/workspace AST clones, test integrity, `#[cfg]` platform coverage masking |
| **TypeScript (`pare-ts`)** | `prettier`, `biome format` | `tsc`, `eslint`, `biome lint` | Barrel/module DAG cycles, duplicate hooks/utilities, hollow tests, platform/env branch coverage |
| **SQL (`pare-sql`)** | `sqlfluff format` | `sqlfluff lint`, DB query planner | View/CTE dependency DAGs, duplicate CTE/subquery logic, static `CASE`/`WHERE` test-fixture coverage |

*(C++ is intentionally excluded from the active lineup to avoid compromising Zero-Config First and No Foreign Runtime Tax.)*

## 3. Rejection Criteria & The Ad-Hoc Bypass Exception

A candidate rule MUST be dropped or demoted to an opt-in language extension if:
- Flagship tools already cover >=80% of its cases with a built-in rule (**see exception below**).
- It produces sustained false positives on idiomatic code without a clean structural mode or burst circuit-breaker.
- It requires full whole-program type solving to be accurate.

### Exception: Auditing Ad-Hoc Bypasses of Flagship Tools
Rules that detect bypasses of established linters/typecheckers/kernels (e.g., `# type: ignore`, `# noqa`, `@ts-ignore`, `#[allow(clippy::all)]`, `sorryAx`) **are in scope** even if the underlying tool theoretically has a flag to ban them—because AI agents routinely inject suppressions to silence strict CI.
- **Reasonable Middle Ground:** Never leave users with no way out. By default, bare/unexplained bypasses emit a **Strong Warning (`warn`)**, and targeted/documented bypasses emit a **Weak Warning (`note`)** with the reason attached—never silently vanishing, while letting repos escalate to `error` via config if desired.
