# Release branch

The orchestrator cuts `release-rc-<n>` from the tip of `ci`. It is single-use. Do not cut it from a previous release branch.

A problem found here is fixed on this branch. The implementer claims it with `scripts/claim <issue> --on release-rc-<n>`. When the gates are green, the orchestrator merges the release branch into `ci`.

When every fix is validated and a person has added `promote-approved`, the orchestrator merges the release branch into `ci` and into `main`, then tags `main`. `main` is not merged back.

CI builds images tagged `:rc` and runs the end-to-end suite in those containers. Commands and the port map are in [protocol/branching.md](../../protocol/branching.md).
