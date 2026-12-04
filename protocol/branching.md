# Branching

Four branch types. Pull request state replaces a ticket board: an open pull request is the hand-off, checks are the gates, comments are the review, and a merge commit is the integration. Labels are in [signals.md](signals.md). Agents never merge and never delete a branch.

```
main        ← receives only: a merge from release-rc-* (a person)
  │
  └─► ci    ← receives only: a merge from a feature branch (ruleset, after approved + green checks)
              and a back-merge from main (a person, after the release tag)
        │
        ├─► feature/<issue>/<slug>     ← implementer commits here
        │     Pull request targets ci. The implementer does not merge it.
        │     The branch is kept after the merge.
        │
        └─► release-rc-<n>             ← cut from ci, single use
              Merged to main by a person, then back-merged to ci.
              The branch is kept after the merge.
```

`<issue>` is the GitHub issue number. That number replaces a tracker key in the branch name.

## Branch types

### main

Production. It receives merges from release branches only. No direct commits. Tag the merge with a semver tag (`v0.1.0`) before the back-merge. Bump the minor version once per issue that ships.

### ci

Integration. It receives feature merges, after the issue is `approved` and the checks are green, and it receives a back-merge from `main` after a release. This is the first place changes meet each other.

### feature/\<issue\>/\<slug\>

Created by [scripts/claim](../scripts/claim) when the issue leaves `ready` or an unassigned `gates-failed`. The implementer commits here and opens a pull request to `ci`. The body contains a line `Issue: #<issue>`. The branch is never deleted.

### release-rc-\<n\>

Cut from the tip of `ci` by a person when they want a promotion candidate. Each release branch is independent: always cut from current `ci`, never from a previous release branch. A fix for a regression found here is a new issue and a new feature branch, not a quiet commit on the release branch. Merged to `main` only after a person approves that promotion, then back-merged to `ci`. Never deleted.

If `ci` has not moved since the last release branch, do not cut another one.

## Who does what

Agents do not create `main`, `ci`, or `release-rc-*`, and they do not merge. The implementer creates only the feature branch, and only through `scripts/claim`.

| Action | When | Who | Command |
|---|---|---|---|
| Create the feature branch | Claim | `scripts/claim` | `git checkout -b feature/<issue>/<slug> origin/ci` |
| Update the feature branch | `ci` moved | implementer | `git rebase ci` while on the feature branch |
| Merge the feature into `ci` | Label `approved` and checks green | ruleset | rebase onto `ci`, then `git merge --no-ff feature/<issue>/<slug>` |
| Cut a release branch | You intend to promote `ci` | a person | `git checkout -b release-rc-<n> ci` |
| Merge the release into `main` | A person approves promotion | a person | `git checkout main && git merge --no-ff release-rc-<n>` |
| Tag `main` | After that merge | a person | `git tag v<x>.<y>.0 -m "..."` |
| Back-merge into `ci` | After the tag | a person | `git checkout ci && git merge --no-ff main` |

The feature merge is the mechanical step in [signals.md](signals.md) under `approved`. The release merge is the human approval in [PHILOSOPHY.md](../PHILOSOPHY.md).

## Rebase

| Merge | Rebase first? | Why |
|---|---|---|
| feature → `ci` | Yes | Straightens the feature commits before they join integration |
| release → `main` | No | Keeps the integration point |
| `main` → `ci` | No | `ci` absorbs `main` |

Never rebase `ci`, a release branch, or `main`. Rebasing a shared branch flattens the points where integration happened.

## Merge strategy

- Every merge uses `--no-ff`, so the graph shows the integration.
- Do not squash.
- Do not fast-forward.
- Do not delete any branch.
- Do not commit directly on `main`. `main` only receives release merges.
- Do not commit directly on `ci`. `ci` only receives feature merges and the back-merge from `main`.

`.githooks/pre-push` refuses a push to `main` or `ci` whose tip is not a merge commit, and it refuses a force-push or a deletion of those branches. Install it with `git config core.hooksPath .githooks`. The authority hook in the harness refuses the same pushes from an agent. See [harness/README.md](../harness/README.md).

Commit subjects are a conventional prefix (`feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `ci`, `build`, `style`, `perf`) or start with `#<issue>:` or `<issue>:`. `.githooks/commit-msg` checks that.

## Gates on each branch

A gate is a command that exits 0 or does not. The factory does not add a model as a gate. A project maps the rows below onto its own commands. The starters do that in `gates.sh`.

Checks that used to ask a model to judge a diff, a design, or a production graph are not gates here. If a project needs that judgement, a person does it at the release merge, or the reviewer says the acceptance criteria are not met and sends the issue back to `in-progress`.

### Feature branch

Run by the implementer, locally, before the pull request is handed over, and again by CI on the pull request.

| # | Gate | Typical command |
|---|---|---|
| 1 | Unit tests | `npm test` or `pytest` |
| 2 | Component tests | the same test command, when the project has them |
| 3 | Behaviour tests, one per acceptance criterion | the same test command |
| 4 | Edge-case tests | the same test command |
| 5 | Build | `npm run build`, `tsc`, or the equivalent |
| 6 | Lint | `npm run lint` or `ruff check` |
| 7 | Format | `prettier --check` or `ruff format --check` |

A failure returns the issue to `gates-failed`. The implementer fixes the branch. Tests that change state should assert the stored data, not only the status code.

### ci

Run by CI after the feature merge, and before anyone cuts a release branch. When the project runs a Docker environment, these commands run in the image tagged `:ci`.

| # | Gate | Command |
|---|---|---|
| 1–7 | The feature-branch commands, on `ci` | the project's test, lint, format, and build |
| 8 | Integration tests, if the project has them | `tests/integration/` |
| 9 | Image build, before an RC is cut | `docker build` of the `ci` revision, when the project ships an image |

### release-rc-\<n\>

Run by CI on the release branch, before a person merges it to `main`.

| # | Gate | Command |
|---|---|---|
| 1 | End-to-end tests, if the project has them | `tests/e2e/` |
| 2 | Image build | `docker build` of the release revision, when the project ships an image |

The human gate is the merge to `main`. No workflow merges that pull request by itself.

### main

Run by CI on `main` after the merge, when the project has smoke tests.

| # | Gate | Command |
|---|---|---|
| 1 | Smoke tests, if the project has them | `tests/smoke/` |

A red smoke test on `main` is a new issue labelled `needs-triage`. It is not a quiet revert by an agent.

### Counts

| Branch | Deterministic gates |
|---|---|
| feature | 7 command groups (a project may fold several into one script) |
| `ci` | those commands, plus integration and an image build when the project has them |
| `release-rc-*` | end-to-end and an image build, when the project has them |
| `main` | smoke, when the project has them |

Add a row when a project grows a suite. Do not add a row that a model has to interpret.

## Environments, when a project runs more than one

The core loop does not need Docker. When a project does run three environments side by side, map them like this. Host ports are offset by 100 so the environments can stay up together. Images are built from the branch, without checking the branch out over a dirty tree.

| Environment | Branch | Image tag | Suite | Question |
|---|---|---|---|---|
| CI (base + ci) | `ci` | `:ci` | `tests/integration/` | Do the components work together? |
| RC (base + ci + test) | `release-rc-<n>` | `:rc` | `tests/e2e/` | Does the system still work as a whole? |
| Prod-parity (base + prod) | `main` | `:prod` | `tests/smoke/` | Is this revision fit to run? |

| Service | CI | RC | Prod-parity |
|---|---|---|---|
| Web | 3000 | 3100 | 3200 |
| Worker | 8001 | 8101 | 8201 |
| Object storage (S3 stand-in) | 9000 | 9100 | 9200 |
| Stub for an upstream model API | 11434 | 11534 | the real endpoint, not the stub |
| Dashboards | — | — | 4000 |

Ports 3000 and 8000 on the host are the person's own servers. Do not kill them. The table's CI web port is the container mapping; bind a different host port if 3000 is taken.

| Push | What CI should run |
|---|---|
| Merge into `ci` | Rebuild the CI image and run the integration suite |
| Push of `release-rc-*` | Rebuild the RC image and run the end-to-end suite |
| Merge into `main` | Rebuild the prod-parity image and run smoke |

Local stand-ins, when you add those environments:

| Production piece | Local stand-in |
|---|---|
| Managed Postgres | Postgres in Compose |
| Object storage | MinIO or any S3-compatible server |
| Managed Redis | Redis |
| A message log | Redpanda or any Kafka-compatible broker |
| An upstream model API | A stub server |
| A metrics stack | A local collector and dashboard |

Skip this whole section until the project actually runs more than one environment.
