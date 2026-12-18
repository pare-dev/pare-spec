## SQL (`pare-sql`) Workflow
- **Zero-config run:** `pare-sql check --format json`
- **Scope:** View/CTE dependency DAGs, duplicate CTE/subquery detection, and static `CASE WHEN` / `UNION` / `WHERE` test-fixture branch coverage using a zero-dependency built-in stdlib parser (with optional `sqlglot` backend for deep multi-dialect AST parsing).
- **Inline syntax:** `-- pare: ignore <rule-id> -- <reason>` and `-- /// pare` ... `-- ///`.
