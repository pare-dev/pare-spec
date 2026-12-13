## Go (`pare-go`) Workflow
- **Zero-config run:** `pare-go check --format json`
- **Impacted tests:** `go test $(pare-go affected ./pkg/foo)`
- **Coverage gate:** Consumes `go test -coverprofile` output and masks inactive `//go:build` and `runtime.GOOS` branches.
- **Inline syntax:** `// pare: ignore <rule-id> -- <reason>` and `// /// pare` ... `// ///`.
