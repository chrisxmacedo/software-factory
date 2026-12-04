# Signals

A signal is a GitHub label on an issue. An issue carries **one** of these labels at a time. The role named below is the only one that acts. The next step is the only step.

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
| `approved` | ruleset | Merge the feature pull request into `ci` when the checks are green. |

`ruleset` is not a model. It is the repository rule that a green, accepted pull request may join `ci`. No agent merges.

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

**Role:** ruleset. **Next step:** merge the feature pull request into `ci` with a merge commit (`--no-ff`) after rebasing the feature branch onto `ci`. Agents do not run the merge. Enable a ruleset that requires the green checks, or have a person press the merge button. That press records the mechanical conditions. It is not the promotion to production.

Promotion is a different act, with no label of its own: a person merges `release-rc-*` into `main`. That is the human approval in [PHILOSOPHY.md](../PHILOSOPHY.md). The commands are in [branching.md](branching.md).
