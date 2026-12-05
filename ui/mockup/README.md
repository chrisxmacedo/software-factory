# Control room mock-up

[control-room.canvas.tsx](control-room.canvas.tsx) is a design mock-up of a control room for this factory. Every number, event, and container status is simulated example data on a timer. The file imports components from `grok/canvas`, the Cursor canvas kit. It does not build as a standalone app, and `scripts/run-gates` does not typecheck or lint it. The starter `tsconfig.json` files only include their own trees.

Nothing in the file reads GitHub or the factory log. A real control room would read GitHub issue, label, check, and pull-request events, plus the append-only log at `.factory/events.jsonl` described in [protocol/telemetry.md](../../protocol/telemetry.md).

Open the file in the Cursor canvas viewer. Keys 1–8 select the sidebar, F R C select the tabs, J K move the feed, and P pauses the timer.

## Sidebar

| Item | What the example shows |
|---|---|
| Needs you | Open `needs-human` briefs, and a release that is `rc-fix-validated` and waiting for `promote-approved`. Answering a brief or adding the label only changes the simulated feed. |
| New request | The work form: outcome, acceptance criteria, notes. Filing it adds a `needs-triage` event. No issue is created. |
| Signals | The Feed tab. |
| Releases | The Repo trees tab. |
| Environments | The C2 architecture tab. |
| Telemetry | Spend, gate pass rate, span volume, cycle time, hot spots, and the collector assertion per environment. |
| Agents | The five roles, the labels each one acts on, and example run counts and spend. |
| Settings | Read-only examples of claim expiry, priority ageing, the hot-spot threshold, wake-ups, and who merges. |

The repository switcher lists this repo as the example project and two other names as not connected.

## Tabs

**Feed.** Counts for each work-state label, then a stream of signals, claims, gates, merges, briefs, and telemetry events. Filters narrow that stream. The side panel is the selected event.

**Repo trees.** A branch graph with lanes for `main`, `ci`, `release-rc-N`, and two feature branches. A table names who writes each tip. A second tree counts example gate failures by path. A path at three failures is marked as a hot spot.

**C2 architecture.** A container diagram for CI (`:ci`), RC (`:rc`), or prod-parity (`:prod`). Web, API, worker, MinIO, Postgres, the OpenTelemetry collector, the LLM stub on CI and RC, and Grafana plus the real model endpoint on prod-parity. Host ports follow the environment offset (CI +0, RC +100, prod-parity +200). A table shows example health, latency, CPU, and request rate, next to the image-gate status for that environment.

## How it maps to the protocol

The pictures follow the written protocol. They are not a second source of truth.

- Labels and the one-role-one-next-step rule are [protocol/signals.md](../../protocol/signals.md). The feed is the same vocabulary: `needs-triage` through `promote-approved`. Priority labels are in the protocol and are not drawn as their own counters here.
- The branch graph is [protocol/branching.md](../../protocol/branching.md). Feature work merges into `ci` with `--no-ff`. A fix found on a release candidate is committed on `release-rc-N` and merged into `ci` once the gates are green. After a person adds `promote-approved`, the orchestrator merges that branch into `ci` and into `main` and tags `main`. The graph never draws a merge of `main` into `ci`.
- Claims, the two-hour expiry, and “a person writes the issue” match [protocol/claims.md](../../protocol/claims.md). The New request form is that issue. Needs you is the `needs-human` brief plus the promotion approval.
- Telemetry is [protocol/telemetry.md](../../protocol/telemetry.md). Spend is the sum of reported run cost. Cycle time is first event to merge into `main`. Three failures in one area open one hot-spot issue. The RC and prod-parity rows restate the collector assertion: spans for `factory-api`, `factory-web`, and `factory-worker`, no error spans, and `factory.errors` at 0. CI does not require that assertion.
- Environments and host ports match [environments/](../../environments/). Image tags are `:ci`, `:rc`, and `:prod`.
- Agents match [agents/](../../agents/). Only the orchestrator merges, cuts the release branch, and tags. The other roles leave labels, claims, and checks.
