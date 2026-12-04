# Feature branch

Branch: `feature/<issue>/<slug>`. Created by [scripts/claim](../../scripts/claim). Spec: [protocol/branching.md](../../protocol/branching.md).

Before the pull request:

1. One failing test per unmet acceptance criterion, then make it pass.
2. Run the service `gates.sh` (tests, lint, format, build).
3. Open a pull request to `ci` with `Issue: #<number>` in the body.

Commit only on the feature branch. Rebase onto `ci` when `ci` has moved. Do not merge the pull request yourself.
