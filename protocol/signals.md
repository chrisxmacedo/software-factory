# Signals

A signal is a GitHub label. An issue carries **one** work-state label at a time. `promote-approved` is the promotion approval a person adds. Priority labels are separate and strengthen with age. The role named below is the only one that acts. The next step is the only step. GitHub events wake that role. [scripts/poll-signals](../scripts/poll-signals) is only the manual fallback.

Pull request checks and comments are evidence. They are not a second board. Branch names and merge state are specified in [branching.md](branching.md). Taking and returning work is specified in [claims.md](claims.md).

| Label | Role | Next step |
|---|---|---|
| `needs-triage` | triage | Write acceptance criteria, then set `ready` or `needs-human`. |
| `ready` | implementer | Claim it: assign yourself and push `feature/<issue>/<slug>`. |
| `claimed` | implementer | Make the first commit, then set `in-progress`. |
| `in-progress` | implementer | Finish the change, run the gates, open a pull request to `ci`. |
| `gates-failed` | implementer | Read the failing check, fix the branch, push. |
| `needs-review` | reviewer | Accept (`approved`) or send it back (`in-progress`) with a comment. |
| `needs-human` | escalation | Write one brief, then stop. |
| `approved` | orchestrator | Merge the feature branch into `ci` with `--no-ff` when the checks are green. |
| `rc-open` | orchestrator | The release branch exists. Run the `:rc` image gate. |
| `rc-fixing` | implementer | Commit the fix on that `release-rc-*` branch. |
| `rc-fix-validated` | orchestrator | Merge `release-rc-*` into `ci`. Do not merge `main` into `ci`. |
| `promote-approved` | orchestrator | Merge `release-rc-*` into `ci` and into `main`, then tag `main`. |
| `priority-urgent` | schedule | Claim this ready issue before any lower priority. |
| `priority-high` | schedule | Claim after urgent issues, before normal ones. |
| `priority-normal` | schedule | Default claim rank. |
| `priority-low` | schedule | Claim after every higher rank. The age job may raise it. |

`promote-approved` is not a work-state label. A person adds it. No agent adds it or removes it. Priority labels are not work states either. An issue carries at most one priority label. The age job raises it. Claim order is highest priority, then oldest `createdAt`.

## needs-triage

A person opened an issue. The factory has not shaped it yet.

**Role:** triage. **Next step:** read the issue. If you can write checkable acceptance criteria, comment them as a list and replace this label with `ready`. If a decision is missing and the text does not answer it, replace this label with `needs-human` and stop. Do not assign yourself. Do not write code.

## ready

Acceptance criteria are on the issue. Nobody owns it.

**Role:** implementer. **Next step:** run [scripts/claim](../scripts/claim). That assigns you and pushes the feature branch in one step. The label becomes `claimed`.

## claimed

Someone is assigned and the feature branch exists. There is no new commit yet, or the claim has not been confirmed with a commit.

**Role:** implementer (the assignee). **Next step:** implement. After the first commit is pushed, replace `claimed` with `in-progress`.

A claim with no commit for two hours returns to `ready`. See [claims.md](claims.md).

## in-progress

The assignee is committing on the feature branch.

**Role:** implementer (the assignee). **Next step:** make the acceptance criteria true, run the gates locally, push, and open a pull request whose base is `ci` and whose body contains `Issue: #<number>`. When the pull request checks are green, the gate workflow replaces this label with `needs-review`. When they are red, it replaces this label with `gates-failed`.

## gates-failed

A deterministic gate exited non-zero on the pull request.

**Role:** implementer. **Next step:** open the failing check, change the code, push. Do not relabel the issue yourself to skip the gate. The workflow sets `needs-review` after a green run. A claim that sits with no commit for two hours is unassigned and stays `gates-failed`, so the next implementer can take it.

## needs-review

The pull request targets `ci` and the required checks are green.

**Role:** reviewer. **Next step:** read the diff and the acceptance criteria. Comment on the pull request. If every criterion is met, replace this label with `approved`. If one is not, name the criterion in the comment and replace this label with `in-progress`. Do not score the diff. Do not merge.

## needs-human

The factory cannot continue from the text that is already on the issue.

**Role:** escalation. **Next step:** if the issue has no comment that starts with `Brief:`, write exactly one:

```
Brief:
Question: <what must be decided>
Facts: <what is already on the issue and in the checks>
Not decided: <the choice you are not making>
```

Then stop. If a `Brief:` comment is already there, do nothing. A person answers on the issue and replaces this label with `ready` or `in-progress`. Agents do not make that choice.

## approved

The reviewer accepted the change and the checks were green.

**Role:** orchestrator. **Next step:** rebase the feature branch onto `ci` if `ci` has moved, then run [scripts/merge](../scripts/merge) `feature/<issue>/<slug> ci`. Do not touch `main`.

## rc-open

The orchestrator has cut `release-rc-<n>` from `ci`.

**Role:** orchestrator. **Next step:** run [scripts/image-gates](../scripts/image-gates) `rc`. Green checks move the release issue to `rc-fix-validated` when nothing is broken, or to `rc-fixing` when a gate fails.

## rc-fixing

A gate failed on the release branch.

**Role:** implementer. **Next step:** `scripts/claim <issue> --on release-rc-<n>` and commit the fix on that branch. Do not open a feature branch. When the gates are green, the release issue becomes `rc-fix-validated`.

## rc-fix-validated

The release branch's gates are green, including the telemetry assertion.

**Role:** orchestrator. **Next step:** [scripts/merge](../scripts/merge) `release-rc-<n> ci`. Do not merge `main` into `ci`. Stop unless `promote-approved` is also present.

## promote-approved

A person has approved promotion. The label sits on the release issue or on the pull request whose head is `release-rc-<n>` and whose base is `main`.

**Role:** orchestrator. **Next step:** `scripts/merge release-rc-<n> ci`, then `scripts/merge release-rc-<n> main --promoted`, then tag `main`. Do not add this label yourself. If it is absent, do not touch `main`.

## priority-urgent

Highest claim rank.

**Role:** the priority schedule, for ageing only. **Next step:** [scripts/claim](../scripts/claim) and [scripts/wake](../scripts/wake) take a ready issue with this label before any other rank. The age job does not raise it further.

## priority-high

**Role:** the priority schedule. **Next step:** claim after every urgent ready issue. The age job raises this to `priority-urgent` when the ready issue is older than 48 hours.

## priority-normal

Default rank when a ready issue has no priority label.

**Role:** the priority schedule. **Next step:** claim after urgent and high. The age job adds `priority-high` after 48 hours.

## priority-low

Lowest rank.

**Role:** the priority schedule. **Next step:** claim last. The age job raises this to `priority-normal` after 48 hours.

## Wake-ups

[`.github/workflows/wake.yml`](../.github/workflows/wake.yml) listens for issue labels, pushes, pull request events, and completed checks. It runs `scripts/wake`, which prints one role and one issue. A headless run starts only when the repository has opted in with the `FACTORY_HEADLESS` variable. `scripts/poll-signals` is the fallback a person runs by hand.
