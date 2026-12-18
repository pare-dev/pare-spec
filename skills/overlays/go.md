## Go (`pare-go`) Workflow
- **Zero-config run:** `pare-go check --format json`
- **Impacted tests:** `go test $(pare-go affected ./pkg/foo)`
- **Coverage gate:** Consumes `go test -coverprofile` output or optional `pare-go-cover` branch coverage JSON and masks inactive `//go:build`, `// +build`, and `runtime.GOOS`/`GOARCH` branches (skips cleanly when absent).
- **Inline syntax:** `// pare: ignore <rule-id> -- <reason>` and `// /// pare` ... `// ///`.
