# Philosophy

This repository is a software factory for Claude Code. It is dim, not dark: machines do the repeatable work, and a person stays at the two points that need a judgement. The rest is a set of signals in Git and a set of commands whose exit codes are final.

## The repository is the coordination layer

Agents do not message each other. They do not sit in a chat, and they do not keep a second board. GitHub is the only place work is visible: labels, assignees, branches, check results, and pull request comments.

An agent wakes up, reads the signals that are already there, does one job, and leaves the next signal behind. Another agent, or a person, notices that signal later. That is stigmergy. The history of the repository is the conversation.

See [protocol/signals.md](protocol/signals.md) for every label, who acts on it, and the single next step.

## Gates decide, models do not

A gate is a command: lint, type check, build, test. It exits 0 or it does not. A failing gate moves the issue to `gates-failed` and the implementer tries again. Nothing in the loop asks a model to score a diff, apply a rubric, or overrule a red check.

Models do three jobs: shape an issue (triage), change the code (implementation), and say whether the diff matches the issue (review). Review is a yes or a no against the acceptance criteria, not a grade. Escalation is the exception path: it writes the question down and stops. It does not pick an answer.

## A person writes the issue and approves the merge

Two moments belong to a person.

1. **Writing the issue.** The factory does not invent the work. A person opens an issue and says what should be true when it is done.
2. **Approving the merge into `main`.** `main` changes only when a person merges a `release-rc-*` branch. Agents do not merge.

Everything between those two moments is mechanical or is one of the three model jobs above. Integrating a feature branch into `ci` is mechanical: the issue carries `approved` and the checks are green. That click, when a person makes it, is not a second product decision. The decision was the acceptance criteria and the green commands. The product decision is promotion to `main`.

## Deterministic by default

Each signal maps to exactly one role and exactly one next step. If two agents could both be right to act, the signal is wrong. Claim rules, expiry, and gate results are scripts. AI is not used to decide which script to trust.

[protocol/claims.md](protocol/claims.md) is the claim rule. [protocol/branching.md](protocol/branching.md) is the branch rule. [CLAUDE.md](CLAUDE.md) is the rule every agent follows while it works.

## Small and generic

Add a piece when a project needs it. The core is the protocol, four agents, the harness, the gates, and three starters (API, web, worker). A product blueprint lives in [optional/idea-template/](optional/idea-template/) and is outside the loop: the factory does not read it, and it is not required to ship a change.

Do not add a tracker, a chat bot, a judge, or a specialist team in advance of a project that is blocked without it.
