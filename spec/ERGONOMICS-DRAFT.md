# Ergonomics & Interop Contracts (v0.1 — Core Contracts Locked)

While individual rules remain provisional, **Rule ID syntax**, **config precedence**, **`[governance]` locks**, **inline directive grammar**, **never-silent suppression visibility**, and **output envelopes** are locked from v0.1 so baselines and CI integrations never need breaking migrations.

## 1. Canonical Rule ID Format (LOCKED)

All rules across every `pare-*` tool MUST use namespaced kebab-case IDs matching:

    ^[a-z][a-z0-9]*/[a-z][a-z0-9-]*$

- **Universal core namespaces:**
  - `dag/<slug>` — `dag/import-cycle`, `dag/layer-violation`, `dag/import-budget`
  - `dedup/<slug>` — `dedup/exact-ast-clone`, `dedup/near-ast-clone`, `dedup/similar-signature`, `dedup/duplicate-symbol`, `dedup/module-similarity`
  - `hygiene/<slug>` — `hygiene/assertionless-test`, `hygiene/tautological-check`, `hygiene/untargeted-test`, `hygiene/tracker-test-name`, `hygiene/ad-hoc-bypass`
  - `coverage/<slug>` — `coverage/project-floor`, `coverage/file-floor`
- **Language-native extension namespaces:**
  - `python/<slug>`, `lean/<slug>`, `go/<slug>`, `rust/<slug>`, `ts/<slug>`, `sql/<slug>`
- **Wildcard selection:** `--select dag/*`, `--ignore dedup/*`, `pare: file-ignore python/*`.

## 2. Zero-Config First

Running `pare-<lang> check` with zero config files MUST:
- Auto-discover source roots, test roots, and VCS ignores (`.gitignore`, `.venv`, `build`, `dist`, `node_modules`, `target`, `.lake`).
- Run high-signal, low-false-positive rules as `error` and heuristic/bypass rules as `warn` (strict promotion via `--preset strict`).
- Skip optional artifact-dependent checks (`coverage/*`) cleanly when no coverage artifact exists.

## 3. Config Discovery, Precedence, & Immutable `[governance]` Locks

### Discovery Order (Highest Wins — No Silent Multi-File Merging)
Walk upward from target path to VCS root; stop at the first config file found (use explicit `extend = "..."` for intentional layering):
1. **CLI flags** (`--config`, `--strict`, `--forbid-inline`, `--select`, `--ignore`)
2. **Inline directives & file metadata blocks** (`/// pare` ... `///`) — **gated by `[governance]` below**
3. **Standalone polyglot config** (`pare.toml` or `.pare.toml`)
4. **Ecosystem-native manifest** (`[tool.pare]` in `pyproject.toml`, `[workspace.metadata.pare]` in `Cargo.toml`, `"pare"` in `package.json`)
5. **Built-in zero-config defaults**

### Immutable `[governance]` Locks
All keys inside `[governance]` (`inline_config`, `forbid_inline_suppressions`, `require_suppression_reason`) are **Governance Locks**:
- They may **only** be set via CLI flags (Level 1) or repository config (Levels 3–4).
- An inline `/// pare` block (Level 2) **cannot** relax or override any `[governance]` lock.

## 4. Polyglot `pare.toml` Semantics

- Top-level sections (`[project]`, `[governance]`, `[rules.*]`) behave identically across all tools.
- Tools silently ignore capability sections they do not implement (e.g., `pare-lean` ignores `[rules.coverage]`).
- Per-language overrides live under `[languages.<lang>.*]` and deep-merge onto top-level defaults (tables merge; lists replace).
- Language-native rules live strictly under `[languages.<lang>.ext]` (or `[tool.pare.ext]` inside native manifests).
- Tools silently ignore unknown `[languages.<other>]` sections, but strictly validate top-level keys and their own `[languages.<self>]` block.

## 5. Deterministic Inline Directive Grammar (LOCKED)

Using the host language's single-line comment prefix (`#`, `--`, `//`):

    directive := PREFIX WS? "pare:" WS action WS rule_list (WS "--" WS reason)? EOL
    action    := "ignore" | "ignore-next-line" | "disable" | "enable" | "file-ignore"
    rule_list := rule_pat ("," WS? rule_pat)*
    rule_pat  := [a-z][a-z0-9]* "/" ([a-z][a-z0-9-]* | "*")
    reason    := <non-empty text to end of line>

- **File metadata block (PEP 723-style):** `<PREFIX> /// pare` ... `<PREFIX> ///` (TOML body; cannot touch `[governance]`).
- **Why `-- <reason>`:** Unambiguous across all 6 languages even when reasons contain parentheses or URLs.

## 6. Never-Silent Suppression Visibility Contract (LOCKED)

Silencing an issue NEVER makes it vanish silently by default:
- **Silenced WITHOUT a reason (`-- <reason>` omitted or blank)** $\rightarrow$ **Strong Warning** (`severity = "warning"`, `strength = "strong"`).
  - If `[governance] require_suppression_reason = true`, escalates to **`error`**.
- **Silenced WITH a reason** $\rightarrow$ **Weak Warning** (`severity = "note"`, `strength = "weak"`) with `suppression_reason` attached verbatim.
- **Ad-hoc bypasses of flagship tools (`hygiene/ad-hoc-bypass`)** follow the exact same symmetry: bare/unexplained bypass $\rightarrow$ **Strong Warning**; documented bypass $\rightarrow$ **Weak Warning** with reason attached.
- **Unsuppressed Strong Warnings (e.g., `hygiene/generated-code`):** Emit `severity = "warning"`, `strength = "strong"`, and `suppressed = false`, incrementing `summary.strong_warnings` only—they do **not** increment `summary.suppressed_unreasoned` (which counts only unreasoned inline suppressions).

## 7. Severity Tiers, JSON/SARIF Envelopes, & Baseline Lockfile

| Tier | Text Label | JSON `severity` / `strength` | SARIF 2.1.0 `level` | Fails `check` (Exit 1)? |
| :--- | :--- | :--- | :--- | :--- |
| Error | `error` | `error` / `hard` | `error` | **Yes** |
| Strong Warning | `warn` | `warning` / `strong` | `warning` | No (Yes with `--fail-on-warn`) |
| Weak Warning | `note` | `note` / `weak` | `note` | No |

- **Exit codes:** `0` pass (errors = 0), `1` policy violation (errors > 0), `2` config/invocation/runtime error.
- **Recommended CLI ergonomics:**
  - Whenever a coverage report is ingested (`--coverage`), implementations MUST emit a concise per-file coverage summary (lines, regions where supported, branches, plus uncovered line numbers for any file below 100%) **by default**—never behind an opt-in flag—in both text output and the JSON report so shortfalls are immediately visible.
  - `--show-missing` remains supported as a compatible explicit flag to display per-file missing line/branch numbers directly in human output without shell post-processing.
  - `pare-<lang> skill install [--dest <path>] [--dry-run]` installs the bundled `SKILL.md` to `~/.gemini/config/skills/pare-<lang>/SKILL.md` by default, using atomic overwrite safe on Windows and POSIX and skipping writes when content is unchanged (`skip_if_unchanged`).
- **Canonical JSON Envelope (`--format json`):**
```json
{
  "schema_version": "0.1",
  "tool": "pare-py",
  "tool_version": "0.1.0",
  "spec_ref": "v0.1.0",
  "summary": {
    "errors": 1,
    "strong_warnings": 1,
    "weak_warnings": 1,
    "suppressed_unreasoned": 1,
    "suppressed_reasoned": 1
  },
  "diagnostics": [
    {
      "rule_id": "dag/import-cycle",
      "severity": "error",
      "strength": "hard",
      "suppressed": false,
      "suppression_reason": null,
      "file": "src/pkg/a.py",
      "line": 12,
      "col": 1,
      "end_line": 12,
      "end_col": 24,
      "message": "Runtime import cycle detected: pkg.a -> pkg.b -> pkg.a",
      "fingerprint": "sha256:9f86d081...",
      "hint": "Move type-only import under `if TYPE_CHECKING:`"
    }
  ]
}
```
- **Baseline Lockfile (`.pare-baseline.json`):** Keyed by `(rule_id, rel_path, fingerprint)` where `fingerprint` is derived from normalized AST/symbol structure (**never** line numbers):
```json
{
  "schema_version": "0.1",
  "entries": [
    {
      "rule_id": "dedup/near-ast-clone",
      "file": "src/pkg/helpers.py",
      "fingerprint": "sha256:9f86d081..."
    }
  ]
}
```
