# Philosophy

This repository is a software factory for Claude Code. It is dim, not dark: machines do the repeatable work, and a person stays at the two points that need a judgement. The rest is a set of signals in Git and a set of commands whose exit codes are final.

## The repository is the coordination layer

Agents do not message each other. They do not sit in a chat, and they do not keep a second board. GitHub is the only place work is visible: labels, assignees, branches, check results, and pull request comments.

An agent wakes up, reads the signals that are already there, does one job, and leaves the next signal behind. Another agent, or a person, notices that signal later. That is stigmergy. The history of the repository is the conversation.

See [protocol/signals.md](protocol/signals.md) for every label, who acts on it, and the single next step.

## Gates decide, models do not

A gate is a command: lint, type check, build, test. It exits 0 or it does not. A failing gate moves the issue to `gates-failed` and the implementer tries again. Nothing in the loop asks a model to score a diff, apply a rubric, or overrule a red check.

Models shape an issue (triage), change the code (implementation), and say whether the diff matches the issue (review). Review is a yes or a no against the acceptance criteria, not a grade. Escalation writes the question down and stops. The orchestrator cuts release branches, merges, and tags. It does not decide that a gate passed, and it does not approve promotion.

## A person writes the issue and approves promotion

Two moments belong to a person. Neither of them is a git command.

1. **Writing the issue.** The factory does not invent the work. A person opens an issue and says what should be true when it is done.
2. **Approving promotion to `main`.** A person adds `promote-approved` on the release pull request. The orchestrator then merges `release-rc-*` into `ci` and into `main`, and tags `main`. A person does not create branches and does not merge. `main` is never merged into `ci`.

Everything between those two moments is mechanical or is one of the model jobs above. Integrating a feature branch into `ci` happens when the issue carries `approved` and the checks are green. The orchestrator runs that merge. The product decision is `promote-approved`. GitHub events wake the one role for that signal. A ready issue's priority rises with age, and claim order is highest priority, then oldest.

## Deterministic by default

Each signal maps to exactly one role and exactly one next step. If two agents could both be right to act, the signal is wrong. Claim rules, expiry, and gate results are scripts. AI is not used to decide which script to trust.

[protocol/claims.md](protocol/claims.md) is the claim rule. [protocol/branching.md](protocol/branching.md) is the branch rule. [CLAUDE.md](CLAUDE.md) is the rule every agent follows while it works.

## Small and generic

Add a piece when a project needs it. The core is the protocol, five agents, the harness, the gates, and three starters (API, web, worker). Each starter ships a Dockerfile and a Compose file. The `:ci`, `:rc`, and `:prod` image builds, and the integration, end-to-end, and smoke suites that run in them, are required gates. A product blueprint lives in [optional/idea-template/](optional/idea-template/) and is outside the loop: the factory does not read it, and it is not required to ship a change.

Do not add a tracker, a chat bot, a judge, or a specialist team in advance of a project that is blocked without it.
