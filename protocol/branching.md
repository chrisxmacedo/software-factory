# Branching

Four branch types. Pull request state replaces a ticket board: an open pull request is the hand-off, checks are the gates, comments are the review, and a merge commit is the integration. Labels are in [signals.md](signals.md). A person writes issues and adds the `promote-approved` label. A person does not create branches and does not merge. The orchestrator does every merge, cuts every release branch, and tags `main`.

```
main        ← orchestrator merges release-rc-* here after a person adds promote-approved
              then tags that merge
              main is never merged into ci
  │
  └─► ci    ← orchestrator merges feature/<issue>/<slug> (--no-ff)
              when the issue is approved and the gates are green
              orchestrator merges release-rc-* here (--no-ff) after each
              validated fix, and again when the release is finished
        │
        ├─► feature/<issue>/<slug>     ← implementer commits product work here
        │     pull request targets ci
        │     the branch is kept
        │
        └─► release-rc-<n>             ← orchestrator cuts this from the tip of ci
              implementer commits release fixes on this branch
              each fix, once the gates are green, is merged into ci
              when every fix is green and promote-approved is set, the orchestrator
              merges this branch into ci and into main, then tags main
              the branch is kept
```

`<issue>` is the GitHub issue number.

## Branch types

### main

Production. It receives a `--no-ff` merge from `release-rc-*` only, and only after a person has added `promote-approved`. The orchestrator performs that merge and then tags it (`v0.1.0`). Bump the minor version once per release. No direct commits. `main` is never merged into `ci` or into any other branch.

### ci

Integration. It receives `--no-ff` merges from feature branches, after the issue is `approved` and the checks are green, and `--no-ff` merges from `release-rc-*` after a fix on that release is validated and again when the release is finished. This is the first place changes meet each other. It does not receive merges from `main`.

### feature/\<issue\>/\<slug\>

Created by [scripts/claim](../scripts/claim) when the issue leaves `ready` or an unassigned `gates-failed` for ordinary work. The implementer commits here and opens a pull request to `ci`. The body contains `Issue: #<issue>`. The branch is never deleted.

### release-rc-\<n\>

Cut from the tip of `ci` by the orchestrator. Each release branch is independent: always cut from current `ci`, never from a previous release branch. A fix for a problem found on this branch is committed **on this branch**, not on a new feature branch. The implementer takes that fix with `scripts/claim <issue> --on release-rc-<n>`.

When the gates on the release branch are green, the orchestrator merges `release-rc-<n>` into `ci`. That happens for each validated fix, so `ci` learns the fix without waiting for production. When every fix is validated and a person has added `promote-approved`, the orchestrator merges the release branch into `ci` and into `main`, then tags `main`. The branch is never deleted.

If `ci` has not moved since the last release branch, do not cut another one.

## Who does what

| Action | When | Who | Command |
|---|---|---|---|
| Create the feature branch | Ordinary claim | [scripts/claim](../scripts/claim) | `git checkout -b feature/<issue>/<slug> origin/ci` |
| Update the feature branch | `ci` moved | implementer | `git rebase ci` while on the feature branch |
| Merge the feature into `ci` | `approved` and gates green | orchestrator | [scripts/merge](../scripts/merge) `feature/<issue>/<slug> ci` |
| Cut a release branch | `ci` is the candidate | orchestrator | `git checkout -b release-rc-<n> ci` |
| Commit a release fix | A problem is found on the release | implementer | `scripts/claim <issue> --on release-rc-<n>`, then commit on that branch |
| Merge a validated fix into `ci` | Gates on the release branch are green | orchestrator | `scripts/merge release-rc-<n> ci` |
| Approve promotion | A person wants `main` to move | a person | Add the `promote-approved` label on the pull request from `release-rc-<n>` to `main`. Do not merge. |
| Merge the release into `ci` and `main` | `promote-approved` is set and the gates are green | orchestrator | `scripts/merge release-rc-<n> ci` then `scripts/merge release-rc-<n> main --promoted` |
| Tag `main` | After the merge into `main` | orchestrator | `git tag v<x>.<y>.0 -m "..."` or `scripts/merge ... main --promoted --tag v<x>.<y>.0` |

No other role merges. `scripts/merge` refuses a source named `main`, and it refuses a destination of `main` unless `--promoted` is set.

## Rebase

| Merge | Rebase first? | Why |
|---|---|---|
| feature → `ci` | Yes | Straightens the feature commits before they join integration |
| release-rc → `ci` | No | Keeps the release fixes as they were validated |
| release-rc → `main` | No | Keeps the integration point |

Never rebase `ci`, a release branch, or `main`.

## Merge strategy

- Every merge uses `--no-ff`, so the graph shows the integration.
- Do not squash.
- Do not fast-forward.
- Do not delete any branch.
- Do not commit directly on `main` or on `ci`.
- Do not merge `main` into `ci`, into a feature branch, or into a release branch.

`.githooks/pre-push` refuses a push to `main` or `ci` whose tip is not a merge commit, refuses a force-push or a deletion of those branches, and refuses a push to `ci` that merges `main` in. Install it with `git config core.hooksPath .githooks`. The authority hook refuses the same pushes from anyone except the orchestrator, and it refuses every merge of `main`. See [harness/README.md](../harness/README.md).

Commit subjects are a conventional prefix (`feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `ci`, `build`, `style`, `perf`) or start with `#<issue>:` or `<issue>:`. `.githooks/commit-msg` checks that.

## Gates on each branch

A gate is a command that exits 0 or does not. The factory does not add a model as a gate. Image build is one of those commands. It is required on `ci`, on `release-rc-*`, and on `main`.

The three environments are part of the core, not an add-on. [scripts/image-gates](../scripts/image-gates) builds the starter images with the tag for that environment and runs the suite against those containers. Compose files live in [environments/compose](../environments/compose) and in each starter.

### Feature branch

Run by the implementer before the pull request is handed over, and again by CI on the pull request. The image for this work is built when the change joins `ci`.

| # | Gate | Command |
|---|---|---|
| 1 | Unit tests | `npm test` or `pytest` |
| 2 | Component tests | the same test command, when the project has them |
| 3 | Behaviour tests, one per acceptance criterion | the same test command |
| 4 | Edge-case tests | the same test command |
| 5 | Build | `npm run build`, `tsc`, or the equivalent |
| 6 | Lint | `npm run lint` or `ruff check` |
| 7 | Format | `prettier --check` or `ruff format --check` |

A failure returns the issue to `gates-failed`. The implementer fixes the same branch the claim names.

### ci

Run by CI on `ci`. Images are tagged `:ci`. Integration tests run against those containers.

| # | Gate | Command |
|---|---|---|
| 1–7 | The feature-branch commands | the project's test, lint, format, and build |
| 8 | Image build | `scripts/image-gates ci` (tag `:ci`) |
| 9 | Integration tests in the `:ci` images | `environments/tests/suite.sh integration` |

### release-rc-\<n\>

Run by CI on the release branch. Images are tagged `:rc`. End-to-end tests run against those containers. A red result is fixed on this branch, then the orchestrator merges the branch into `ci` once the gates are green.

| # | Gate | Command |
|---|---|---|
| 1 | Image build | `scripts/image-gates rc` (tag `:rc`) |
| 2 | End-to-end tests in the `:rc` images | `environments/tests/suite.sh e2e` |

The human step is the `promote-approved` label. The orchestrator merges after that label is present and these gates are green.

### main

Run by CI on `main` after the orchestrator merges and tags. Images are tagged `:prod`. Smoke tests run against those containers.

| # | Gate | Command |
|---|---|---|
| 1 | Image build | `scripts/image-gates prod` (tag `:prod`) |
| 2 | Smoke tests in the `:prod` images | `environments/tests/suite.sh smoke` |

A red smoke test on `main` is a new issue labelled `needs-triage`. It is not a quiet revert by an agent.

### Counts

| Branch | Deterministic gates |
|---|---|
| feature | tests, lint, format, build |
| `ci` | those commands, plus the `:ci` image build and integration tests |
| `release-rc-*` | the `:rc` image build and end-to-end tests |
| `main` | the `:prod` image build and smoke tests |

## Environments

Three environments run side by side. Host ports are offset by 100. Images are built for the branch's tag, not from whatever happens to be checked out.

| Environment | Branch | Compose project | Image tag | Suite | Question |
|---|---|---|---|---|---|
| CI (base + ci) | `ci` | `factory-ci` | `:ci` | integration | Do the components work together? |
| RC (base + rc) | `release-rc-<n>` | `factory-rc` | `:rc` | e2e | Does the system still work as a whole? |
| Prod-parity (base + prod) | `main` | `factory-prod` | `:prod` | smoke | Is this revision fit to run? |

| Service | Container port | CI | RC | Prod-parity |
|---|---|---|---|---|
| Web | 3000 | 3000 | 3100 | 3200 |
| API | 8080 | 8080 | 8180 | 8280 |
| Worker | 8080 | 8001 | 8101 | 8201 |
| Object storage (MinIO) | 9000 | 9000 | 9100 | 9200 |
| Upstream model stub | 11434 | 11434 | 11534 | the real endpoint, not the stub |
| Dashboards | 3000 | — | — | 4000 |

Ports 3000 and 8000 on a person's laptop may already be in use. The CI web port in the table is the published mapping for the factory stack. Each starter also ships its own `compose.yml` and `Dockerfile`, and the factory stack builds those Dockerfiles.

```bash
export IMAGE_TAG=ci
docker compose -f environments/compose/docker-compose.yml -f environments/compose/docker-compose.ci.yml build
scripts/image-gates ci
```

Use `IMAGE_TAG=rc` with `docker-compose.rc.yml`, and `IMAGE_TAG=prod` with `docker-compose.prod.yml`.

| Push | What CI runs |
|---|---|
| Merge into `ci` | Build `:ci` and run integration |
| Push of `release-rc-*` | Build `:rc` and run end-to-end |
| Merge into `main` | Build `:prod` and run smoke |

Local stand-ins inside the compose files:

| Production piece | Container |
|---|---|
| Managed Postgres | `postgres:16-alpine` |
| Object storage | MinIO |
| Managed Redis | `redis:7-alpine` |
| An upstream model API | `environments/llm-stub` on CI and RC |
| A metrics stack | Grafana on prod-parity, host port 4000 |
