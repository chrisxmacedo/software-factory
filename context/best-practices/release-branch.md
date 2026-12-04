# Release branch

`release-rc-<n>` is cut from the tip of `ci` by a person. It is single-use. Do not cut it from a previous release branch.

CI runs end-to-end tests and an image build when the project has them. A person merges the release branch into `main`, tags that merge, and back-merges `main` into `ci`.

A regression found on the release branch is a new issue, not a direct commit on the release branch. Commands and the environment map are in [protocol/branching.md](../../protocol/branching.md).
