# Claims

A claim is how an implementer takes an issue. It is one script, [scripts/claim](../scripts/claim), so the assignee and the branch appear together. [scripts/release](../scripts/release) puts the issue back. The labels are defined in [signals.md](signals.md).

## One rule per signal

| Signal | Claim rule |
|---|---|
| `needs-triage` | Nobody claims it. Triage does not assign. |
| `ready` | The implementer runs `scripts/claim <issue> [slug]`. |
| `claimed` | The assignee works. The first pushed commit moves it to `in-progress`. |
| `in-progress` | The assignee keeps it until the pull request exists and the gates have run. |
| `gates-failed` | An unassigned issue can be claimed. `scripts/claim` accepts it. |
| `needs-review` | Nobody claims it. The reviewer does not assign. |
| `needs-human` | Nobody claims it. Escalation does not assign. |
| `approved` | Nobody claims it. The ruleset merges the pull request. |

An implementer holds one active claim. The script refuses a second issue that is already `claimed`, `in-progress`, or `gates-failed` and assigned to the same person.

## Atomic claim

`scripts/claim` does both halves, or it undoes the first half.

1. The issue is open, unassigned, and labelled `ready` or `gates-failed`.
2. The working tree is clean, and `ci` exists on `origin`.
3. The script assigns you and sets `claimed` (and removes the previous state label).
4. It reads the assignees back. If you are not the only assignee, it stops and releases.
5. It creates or checks out `feature/<issue>/<slug>` from `ci` when the branch is new, or from the existing remote branch when one is already there. It does not delete commits.
6. It pushes the branch and comments `Claimed at <UTC timestamp> by <login> on <branch>.`
7. If the push fails, it runs `scripts/release` and restores the previous label.

Two people can still race the assign call. The read-back in step 4 is the check. The loser releases. That is as atomic as the GitHub API gets; do not split the script into hand-run commands.

The slug is lowercase words separated by hyphens. If you omit it, the script derives one from the title.

## Expiry

A claim expires when the branch has had **no commit for 2 hours**, measured from the later of the `Claimed at` comment and the newest commit on `feature/<issue>/*`.

[scripts/release](../scripts/release) `--stale` applies that rule. [The scheduled workflow](../.github/workflows/claim-expiry.yml) runs it. Override the window with `--hours` or `CLAIM_EXPIRY_HOURS` when you are testing. `CLAIM_NOW` fixes the clock.

| Current label | After expiry |
|---|---|
| `claimed` | Unassigned, label `ready`, comment explaining the expiry. |
| `in-progress` | Unassigned, label `ready`, same comment. The branch stays. |
| `gates-failed` | Unassigned, label stays `gates-failed`. |

Expiry does not touch `needs-review`, `approved`, `needs-human`, `ready`, or `needs-triage`. It does not delete the branch. Branches are kept; see [branching.md](branching.md).

## Release by hand

`scripts/release <issue>` returns a claim you hold: unassign, remove `claimed` and `in-progress`, set `ready`, comment. Use it when you stop before the work is done. Do not use it to walk away from a red gate if you intend to keep the issue; expiry covers a silent claim, and `gates-failed` stays on the issue when the gate is the reason the work is unfinished and the assignee has gone quiet.
