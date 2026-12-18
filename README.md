# pare-spec (v0.1-draft)

A boundary-first specification and template hub for the **`pare`** family of ecosystem-native, deterministic structural hygiene tools.

| Tool | Language | Native Primitives | Status |
| :--- | :--- | :--- | :--- |
| `pare-py` | Python | `ast`, `tokenize`, `coverage.json` | Active (Next) |
| `pare-lean` | Lean 4 | `Lean.Elab.runFrontend`, `InfoTree`, `Expr` | Planned |
| `pare-go` | Go | `go/ast`, `go/parser`, `coverprofile` | Planned |
| `pare-rs` | Rust | `syn`, `cargo metadata`, `cargo llvm-cov` | Planned |
| `pare-ts` | TypeScript | TypeScript Compiler API, V8/Istanbul | Planned |
| `pare-sql` | SQL | SQL AST parser, static branch fixtures | Planned |

## Core Premise

Modern ecosystems already have strong formatting, intra-file linting, and type/kernel checking. Yet AI-assisted and fast-moving codebases routinely pass strict linters while accumulating **cross-unit structural rot**: near-duplicate helpers across files, runtime import cycles, hollow or tautological tests, ad-hoc linter bypasses, unguarded OS mocks, and vacuous or bloated proofs.

This specification operates as a **negative-space charter**:
- **Assumptions & Positioning** (`spec/ASSUMPTIONS.md`): Toolchain positioning, trust and determinism guarantees, testing/family contracts, and external tooling policy.
- **Testing & Producer Contracts** (`spec/TESTING.md`, `spec/PRODUCERS.md`, `schemas/pare-coverage.schema.json`): Explicit assertions, mutation/scale/branch-coverage/dogfood gates, and opt-in external producer/backend contracts (`pare-go-cover`, optional `sqlglot`).
- **Strict Anti-Objectives & Core Contracts** (`spec/ANTI-OBJECTIVES.md`, `spec/ERGONOMICS-DRAFT.md`): Non-negotiable fences against duplicating existing tools, plus locked Rule ID, governance, and suppression visibility semantics.
- **Loose Objectives** (`spec/OBJECTIVES-DRAFT.md`): Provisional candidate domains that must earn promotion empirically.

## The Three-Gate Admission Test

No candidate rule graduates from `draft` to `stable` unless it passes all three gates empirically:
1. **Non-Duplicative:** A minimal fixture **passes** the ecosystem's flagship tools under strict settings (e.g., `ruff check --select ALL` + `mypy --strict`, or `lake build` + `Batteries` linters) yet **fails** this rule (or qualifies under the Ad-Hoc Bypass Exception).
2. **Feasible (Minimal Work & Deterministic):** Runs locally in native ecosystem code with zero cloud services, zero LLM calls, zero foreign runtimes, and bounded complexity.
3. **Actionable:** Emits a deterministic, unambiguous diagnostic with a low false-positive rate (or clean mode/circuit-breaker) on mature, human-curated repositories.

## Rule Maturity Lifecycle

- `seed` — Extracted from real-world pain points (e.g., `llama_mcp_bridge` meta-tests); awaiting multi-repo calibration.
- `candidate` — Hypothesized rule awaiting prototype & empirical benchmark.
- `validated` — Passed the Three-Gate Test on a native tool + multi-repo benchmark.
- `stable` — Frozen rule ID, semantics, and conformance fixtures across tools.

## Bootstrapping & Syncing Child Repos

```bash
# Show all targets (checkers and producers), commands, and flags
python3 tools/sync_template.py --help

# Stamp out a new checker or producer repository (add --dry-run to preview)
python3 tools/sync_template.py init python ../pare-py --org pare-dev
python3 tools/sync_template.py init go-cover ../pare-go-cover --org pare-dev

# Pull managed-file or SKILL edits made in a child repo back into pare-spec
python3 tools/sync_template.py pull ../pare-py

# Mirror updated managed files, workflows, schemas, and SKILL.md out to child repos
python3 tools/sync_template.py mirror ../pare-py ../pare-go ../pare-go-cover
```