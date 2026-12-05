# software-factory

A lean, generic, AI-native software factory for Claude Code. The repository is the coordination layer. Agents do not message each other. Labels, assignees, branches, checks, and pull request comments are the signals. Gates are commands, including the image build for `:ci`, `:rc`, and `:prod`. A person writes the issue and adds `promote-approved`. The orchestrator does every merge and the tag. GitHub events wake the role. Polling is only a fallback.

The full argument is in [PHILOSOPHY.md](PHILOSOPHY.md). The rules agents follow are in [CLAUDE.md](CLAUDE.md).

This tree was seeded from the public [dark-factory](https://github.com/chrisxmacedo/dark-factory) templates and then cut down. It is not a product. Copy a starter, or work in this repo, and replace nothing that is already generic.

## How a change moves

```
needs-triage → triage → ready
ready → claim → claimed → in-progress → pull request to ci
checks red → gates-failed → implementer, on the same branch
checks green → needs-review → reviewer → approved
approved → orchestrator merges the feature into ci (--no-ff)
orchestrator cuts release-rc-N from ci
a fix found there is committed on release-rc-N, then merged into ci once the gates are green
a person adds promote-approved → orchestrator merges release-rc-N into ci and into main, then tags main
main is never merged into ci
stuck → needs-human → escalation writes a brief → a person answers
```

Each label has one role and one next step: [protocol/signals.md](protocol/signals.md). Taking the work is [protocol/claims.md](protocol/claims.md). Branches are [protocol/branching.md](protocol/branching.md).

## Layout

| Path | What it is |
|---|---|
| [PHILOSOPHY.md](PHILOSOPHY.md) | Why the factory is dim, not dark |
| [CLAUDE.md](CLAUDE.md) | Rules for every agent |
| [protocol/](protocol/) | Signals, claims, branching, gates, [telemetry](protocol/telemetry.md) |
| [agents/](agents/) | Triage, implementer, reviewer, escalation, orchestrator |
| [harness/](harness/) | Claude Code settings, GitHub MCP, authority hook, headless runs, schedule |
| [environments/](environments/) | Compose for CI, RC, and prod-parity, plus the suites that run in those images |
| [scripts/](scripts/) | `setup-labels`, `claim`, `release`, `merge`, `run-gates`, `image-gates`, `check-environments` |
| [context/](context/) | Coding practices ported for the starters |
| [starters/api](starters/api/) | FastAPI service |
| [starters/web](starters/web/) | Next.js service |
| [starters/worker](starters/worker/) | Job worker |
| [optional/idea-template/](optional/idea-template/) | Product blueprint. Outside the core. The factory does not read it |
| [ui/mockup/](ui/mockup/README.md) | Control room design mock-up. Simulated data. The canvas kit renders it; the gates do not compile it |
| [.github/workflows/gates.yml](.github/workflows/gates.yml) | Deterministic gates |
| [.github/workflows/claim-expiry.yml](.github/workflows/claim-expiry.yml) | Returns a claim after two hours without a commit |

## Run it locally

```bash
git config core.hooksPath .githooks
python3 -m pip install pytest ruff
bash scripts/run-gates
bash scripts/setup-labels --dry-run
harness/scripts/claude-headless.sh --dry-run --agent triage --prompt-file harness/prompts/triage.md
harness/scripts/install-schedule.sh --print
```

`scripts/run-gates` runs the unit tests, compiles the hook, checks the shell, and runs each starter's `gates.sh`. Starter gates that need a database or `npm install` run only their convention checks until those tools are present. The commands are in each `gates.sh`.

Claim and release talk to GitHub through `gh`:

```bash
scripts/setup-labels
scripts/claim 12 add-search
scripts/release 12
scripts/release --stale --hours 2
```

A claim is the assignment and the feature branch together. If the push fails, the assignment is removed. A claim with no commit for two hours goes back to `ready`. The branch is kept.

## Use a starter

```bash
cp -a starters/api ../your-api
cd ../your-api
# fill .env from .env.example, then:
bash gates.sh
```

Do the same for `starters/web` and `starters/worker`. Copy `.githooks/` if the service should refuse a direct push to `main` and `ci`. Point Claude Code at `agents/` (this repo already links them from `.claude/agents/`).

## What this factory does not include

No second board, no chat bridge, no model rubric, no delivery-team installer, and no organisation-specific names. Add a piece when a project is blocked without it. The blueprint under `optional/` is reference material for a person writing an issue, not a stage in the loop.
