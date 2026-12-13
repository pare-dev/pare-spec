## Rust (`pare-rs`) Workflow
- **Zero-config run:** `pare-rs check --format json`
- **Coverage gate:** Consumes `cargo llvm-cov --json` and masks inactive `#[cfg(target_os = ...)]` branches.
- **Bypass hygiene:** Avoid blanket `#[allow(clippy::all)]` or undocumented `#[allow(...)]`.
- **Inline syntax:** `// pare: ignore <rule-id> -- <reason>` and `// /// pare` ... `// ///`.
