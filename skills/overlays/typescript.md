## TypeScript (`pare-ts`) Workflow
- **Zero-config run:** `pare-ts check --format json`
- **Impacted tests:** Use `pare-ts affected <files>` to run targeted `vitest`/`jest` suites first.
- **Coverage gate:** Consumes V8/Istanbul coverage artifacts and masks inactive `process.platform` guards.
- **Bypass hygiene:** Avoid bare `@ts-ignore` / `eslint-disable`; prefer `@ts-expect-error` with a specific rationale.
- **Inline syntax:** `// pare: ignore <rule-id> -- <reason>` and `// /// pare` ... `// ///`.
