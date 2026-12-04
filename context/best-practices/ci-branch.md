# ci

`ci` is where feature branches and validated release fixes meet. The orchestrator merges them with `--no-ff` after the gates are green. `main` is never merged into `ci`.

CI builds the starter images tagged `:ci` and runs the integration suite in those containers. See [protocol/branching.md](../../protocol/branching.md) and [scripts/image-gates](../../scripts/image-gates).
