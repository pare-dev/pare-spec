## SQL (`pare-sql`) Workflow
- **Zero-config run:** `pare-sql check --format json`
- **Scope:** View/CTE dependency DAGs, duplicate CTE/subquery detection, and static `CASE WHEN` / `UNION` / `WHERE` test-fixture branch coverage.
- **Inline syntax:** `-- pare: ignore <rule-id> -- <reason>` and `-- /// pare` ... `-- ///`.
