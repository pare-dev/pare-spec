## Lean 4 (`pare-lean`) Workflow
- **Check proof hygiene:** `pare-lean check --format json`
- **Kernel-verified compression (preview first):** `pare-lean fix --diff`, then `pare-lean fix`
- **Soundness gates (`lean/silenced-non-validity`):** Never leave `sorry`, `admit`, custom axioms, vacuous `False` hypotheses in theorem signatures, or `True` theorem goals in non-draft modules.
- **Auto-compression:** Every `--fix` edit is re-elaborated against the pre-declaration `Environment` and rejected automatically if `Expr.eqv` or axiom footprint changes.
- **Inline syntax:** `-- pare: ignore <rule-id> -- <reason>` and `-- /// pare` ... `-- ///`.
