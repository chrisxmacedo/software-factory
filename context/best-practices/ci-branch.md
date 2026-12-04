# ci

`ci` is where feature branches meet. It receives a merge commit from a feature pull request after the issue is `approved` and the checks are green, and a back-merge from `main` after a release.

Agents do not commit here. CI runs the same commands as the feature branch, plus integration tests and an image build when the project has them. See [protocol/branching.md](../../protocol/branching.md).

A red check on the feature pull request never lands on `ci`, because the ruleset requires the checks.
