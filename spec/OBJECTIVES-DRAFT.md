# Objectives Draft (v0.1 — Intentionally Provisional)

Everything below is a **working hypothesis**. Candidate rules, default thresholds, and secondary CLI surfaces will evolve empirically as `pare-py` and `pare-lean` are benchmarked on real repositories.

## 1. Candidate Problem Domains

### Area A: Dependency Topology (`dag/*`)
* `[seed]` `dag/import-cycle` — Runtime/compile-time import cycles ignoring type-only guards (`TYPE_CHECKING`, etc.). For Python, `[languages.python.rules.dag].include_local_imports` defaults to `false` so function-scoped deferred imports are excluded from `dag/import-cycle` while remaining tracked for `dag/import-budget` and `affected`.
* `[candidate]` `dag/layer-violation` & `dag/import-budget` — Layer boundary contracts and transitive import caps.
* *Open questions:* Relative import & re-export edge cases across ecosystems; default vs. opt-in budgets.

### Area B: Cross-Unit Structural Deduplication (`dedup/*`)
* `[seed]` `dedup/exact-ast-clone` — Exact identifier/universe-normalized body or type clones above a statement floor.
* `[seed]` `dedup/similar-signature` — High symbol-name similarity + high parameter-set Jaccard (excluding `self`/`cls`), gated by a normalized AST body similarity floor (`>= 0.35`) so symmetric paired APIs (`mask`/`unmask`, `verify_*`/`write_*`, `list_*`/`get_*`) with distinct implementations are not falsely flagged.
* `[seed]` `dedup/duplicate-symbol` — Exact module-level free-function name collisions (scoped via AST parent, not column offset), excluding configured entry-point symbols (`[rules.dedup].ignore_symbols`, default `["main"]` in Python).
* `[candidate]` `dedup/near-ast-clone` — Subtree k-gram AST Jaccard via pluggable `FeatureExtractor`s.
* `[candidate]` `dedup/module-similarity` — Cross-module structural/tactic n-gram overlap.
* **Trait / Protocol / Interface Scanning & Burst Circuit-Breaker:**
  * Do **not** blindly exempt trait/protocol/OOP methods from scanning—real duplicated logic across implementations still matters (and hints should lean into native defaults/mixins/traits).
  * Enforce a **burst circuit-breaker** (`burst_threshold`, e.g., `10`): if any single class hierarchy, trait family, or rule exceeds the burst cap, collapse it into one summary **warning** instead of exploding, and print the exact CLI flag / config key (`--dedup-methods=...` / `method_mode = ...`) so users pick the right mode intentionally.

### Area C: Test & Proof Integrity (`hygiene/*`)
* `[seed]` `hygiene/assertionless-test` — Zero recognized assertions. Must verify the testing receiver or assertion call target rather than bare method names (rejecting setup-only helpers such as `t.Helper()` and empty or assertionless subtest wrappers), index native primitives (`assert`, `unittest` `self.assert*`, `pytest.raises`, Go `t.Error*`/`t.Fatal*`), project-local helper calls (`assert_*`, `verify_*`, `check_*`, `extra_assert_calls`), and `conftest.py` fixtures before flagging. Assertions placed inside dead `if false` blocks do **not** satisfy `hygiene/assertionless-test`.
* `[seed]` `hygiene/tautological-check` — Self-comparisons (`x == x`), constant comparisons (`1 == 1`), always-true/false assertion guards (`assert True`, `if false { ... }`), or vacuous Lean `False`-hypothesis / `True`-goal theorem signatures.
* `[seed]` `hygiene/untargeted-test` — Test files never referencing the target package (accounting for fixture-injected targets).
* `[seed]` `hygiene/tracker-test-name` — Scratch/phase/cluster test names (`test_c1_*`, `test_phase_*`).
* `[candidate]` `hygiene/ad-hoc-bypass` — Strong warning on bare/unexplained flagship bypasses (`# type: ignore`, `# noqa`, `@ts-ignore`, `#[allow(clippy::all)]`); weak warning (with reason) on documented ones. Hints are tailored: when an explicit error code is already present (e.g., `type: ignore[index]`, `noqa: BLE001`), prompt only to attach `-- <reason>`; when bare, prompt for both the error code and `-- <reason>`.
* `[candidate]` `hygiene/generated-code` — Emits a Strong Warning (`severity = "warning"`, `strength = "strong"`) on detected generated files when configured to audit them; when unsuppressed, `suppressed` is `false` and it does **not** increment `suppressed_unreasoned`.
* `[candidate]` `test/ignored-error` — Blank-identifier error discards in tests, covering both multi-value call discards (e.g., `_, _ = fn()`) and explicit variable discards (`_ = err`).
* `[candidate]` Deterministic AI smells (mock-dominated assertions, backward-slice dead setup, phantom pass-through wrappers).

### Area D: Platform-Aware Coverage Governance (`coverage/*` — Optional Capability)
* `[seed]` `coverage/project-floor` & `coverage/file-floor` — Static AST evaluation of platform guards (`sys.platform`, `os.name`, `platform.system()` in Python; `//go:build` in Go; `#[cfg(target_os)]` in Rust; `process.platform` in TS) to mask inactive host branches against coverage artifacts. `coverage/project-floor` covers both project-level line and branch floor checks. Cleanly omitted in `pare-lean` and `pare-sql`.
* **Floor configuration & precedence:** `[rules.coverage]` supports `project_min` (shorthand project-wide floor applied to both line and branch coverage unless overridden by explicit `line_floor` / `branch_floor`), global `line_floor` / `branch_floor`, `file_min`, and per-glob `groups` in either inline (`groups = { "pkg/core/*" = 90.0 }`) or table (`[rules.coverage.groups]`) form. Effective per-file floor precedence is strictly: `file_min` > `groups` > global `line_floor` / `branch_floor` (falling back to `project_min`).
* **Diagnostic flag (`--show-missing`):** Recommended CLI flag to print per-file missing line and branch numbers directly in human output without requiring shell post-processing.

### Area E: Verification-Gated Auto-Compression (`autofix` — Optional Capability)
* `[candidate]` `lean/dead-have`, `lean/unused-obtain-var`, `lean/noop-tactic`, `lean/unused-simp-arg`, `lean/collapsible-block` gated by isolated single-declaration kernel re-elaboration.

### Area F: Language-Native Extensions (`<lang>/*`)
* **Python seeds (`python/*`):**
  * `[seed]` `python/global-os-name-monkeypatch`
  * `[seed]` `python/killpg-without-create`
  * `[seed]` `python/unstubbed-termios-tty`
  * `[seed]` `python/invalid-dunder-all` (static AST export check)
* **Rust mappings (`rust/*`):**
  * `dag/*` — Intra-crate module `use` cycles, layer violations, and transitive import budgets (since Rust forbids crate-level cycles at compile time).
  * `hygiene/*` — Recognizes `#[test]`, `assert!`, `assert_eq!`, `assert_ne!`, and `#[should_panic]` for `hygiene/assertionless-test`, and flags blanket/undocumented `#[allow(clippy::all)]` / `#[allow(...)]` under `hygiene/ad-hoc-bypass`.
* **Lean mappings & candidates (`lean/*`):**
  * `dag/*` — Module `import` cycles, layer violations, and transitive import budgets across `.lean` files.
  * `hygiene/*` — Uses `-- pare:` inline directives; `[candidate]` `lean/silenced-non-validity` (`sorry`, `admit`, `sorryAx`/custom axioms, vacuous `False`-hypothesis / `True`-goal theorem signatures) + Area E kernel-verified compression rules.
* **SQL mappings & extensions (`sql/*`):**
  * `dag/*` — View and CTE dependency cycles (`dag/import-cycle`), layer violations, and transitive view/CTE dependency budgets across `.sql` files.
  * `dedup/*` — Exact and near-duplicate CTEs and subqueries across queries/views (`dedup/exact-ast-clone`, `dedup/near-ast-clone`, `dedup/duplicate-symbol` for duplicate view/CTE names).
  * `hygiene/*` — Static `CASE WHEN` / `WHERE` / `UNION` test-fixture branch checks, tautological predicates (`1 = 1`, `x = x`), and ad-hoc linter bypasses (`-- noqa`).
  * Dialect config: `[languages.sql].dialect` defaults to `"ansi"` (covering common ANSI + Postgres/SQLite/DuckDB/Snowflake DDL/CTE/view syntax in the built-in stdlib walker, with dialect-specific syntax delegated to optional `sqlglot`).

## 2. AI-Agent Acceleration (Exploratory)

Because the engine already computes the module DAG, symbol table, and test-to-source import graph:
* `[candidate]` Impacted-test discovery (`affected`) and structural symbol/DAG indexing (`map`) to speed up agent test navigation and prevent helper hallucination. *(Exact boundary between `check` and standalone subcommands remains open to empirical refinement.)*
* `[candidate]` Bundled agent skill (`SKILL.md`, built from `SKILL.base.md` + language overlay), installable via `pare-<lang> skill install [--dest <path>] [--dry-run]` (default destination: `~/.gemini/config/skills/pare-<lang>/SKILL.md`), using atomic overwrite safe on Windows and POSIX and `skip_if_unchanged` when content is already identical.

### Target Environment & Static Branch Masking (`[rules.coverage.env]`)

- **Host-Inferred Zero-Config Default:** When `[rules.coverage.env]` is unset, implementations infer known target constants from the host runtime (e.g., `sys.platform` / `os.name` in Python, `runtime.GOOS` / `runtime.GOARCH` in Go, `process.platform` / `process.arch` in TypeScript, `std::env::consts::OS` / `ARCH` in Rust).
- **Explicit Constant Map (`[rules.coverage.env]`):** Repositories may override or extend static symbol bindings in `pare.toml` (or `[languages.<lang>.rules.coverage.env]`) to represent coarse OSes, granular SDK/API levels (e.g., `"sys.getandroidapilevel()" = 34`), or custom device/build targets (e.g., `"TARGET_PLATFORM" = "switch"`).
- **Three-Valued Static Evaluation:** Guard expressions are evaluated using three-valued logic (`True`, `False`, `None` = unknown). Only branches provably unreachable (`False`) under the active constant map are excluded from uncovered line/branch counts; any symbol omitted from `[rules.coverage.env]` evaluates to `None` so both branches remain enforced.

## 3. Post-`0.1.x` Considerations

- **`coverage.json` staleness detection:** Detecting when a pre-generated `coverage.json` is older than modified source files is deferred past `0.1.x`. Coverage providers remain minimal and are **not** required to emit per-file content hashes while `coverage.py` does not.
