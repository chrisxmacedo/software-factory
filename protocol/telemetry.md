# Telemetry

Two layers. Both are deterministic. A model does not score them.

App telemetry is a gate on the release and production environments. Factory telemetry is an append-only log of agent runs and gate results. Branch rules are in [branching.md](branching.md). Signals are in [signals.md](signals.md).

## App telemetry

Every Compose environment (each starter, and the factory stack under [environments/compose](../environments/compose)) runs an OpenTelemetry collector. Services export OTLP to `otel-collector:4317`. The collector writes traces and metrics to files under its volume.

| Environment | Tag | Suite | Telemetry assertion |
|---|---|---|---|
| CI | `:ci` | integration | collector is up; the suite does not read it |
| RC | `:rc` | e2e | [assert_telemetry.py](../environments/tests/assert_telemetry.py) |
| Prod-parity | `:prod` | smoke | the same assertion |

The assertion exits 0 only when all of these are true:

- A span exists for `factory-api`, `factory-web`, and `factory-worker`.
- No span has status `ERROR`.
- Every `factory.errors` point is 0. A missing error metric is a failure on e2e and smoke, because the services publish that gauge at 0 when they are healthy.

`scripts/image-gates rc` and `scripts/image-gates prod` run the suite, then the assertion. A non-zero exit is `gates-failed`. Nothing in this step asks a model to interpret a graph.

## Factory telemetry

Every agent run and every recorded gate is one JSON object, appended to `.factory/events.jsonl`. That directory is gitignored. The file is append-only: [scripts/telemetry-log](../scripts/telemetry-log) refuses to rewrite earlier lines, and a repeated GitHub run id is ignored.

| Field | Meaning |
|---|---|
| `ts` | UTC timestamp |
| `kind` | `agent_run`, `gate`, `github`, or `merge` |
| `issue` | Issue number, when the run knows it |
| `role` | triage, implementer, reviewer, escalation, or orchestrator |
| `gate` | `feature`, `ci`, `rc`, or `prod` |
| `result` | `pass` or `fail` |
| `attempt` | Retry count for that run, starting at 1 |
| `cost_usd` | Model spend, when the headless runner's JSON reports it |
| `input_tokens`, `output_tokens` | Token counts from that same JSON |
| `github_run_id` | Actions run id, for events imported from GitHub |
| `event` | Short name: `merge`, a workflow name, or `agent_run` |

### Where events are written

- [harness/scripts/claude-headless.sh](../harness/scripts/claude-headless.sh) appends an `agent_run` after each real run. `FACTORY_ISSUE` is the issue. Cost and tokens are copied from the Claude JSON log when those fields are present.
- [scripts/merge](../scripts/merge) appends a `merge` when a branch joins `ci` or `main`.
- [scripts/image-gates](../scripts/image-gates) appends a `gate` for `ci`, `rc`, or `prod`.
- `.github/workflows/gates.yml` appends a `github` event for the Actions run. The file on the runner is uploaded as an artifact. A checkout pulls the same runs into the local log with [scripts/telemetry-import-github](../scripts/telemetry-import-github).

### Summary

```bash
scripts/telemetry-summary
```

The summary prints three numbers computed only from the log:

- Cycle time per issue, from the first event for that issue to the first `merge` into `main`.
- Failure hot spots: gate and role pairs with the most `fail` results.
- Spend: the sum of `cost_usd`, `input_tokens`, and `output_tokens`.

Missing cost fields add nothing. They do not become a guess.

## Feedback

[scripts/telemetry-feedback](../scripts/telemetry-feedback) reads this log. When the same `area` (or gate and check name) has failed at least three times, it opens one `needs-triage` issue whose body starts with `Hot spot: <area>`. If an open issue already contains that line, it does not open another. [`.github/workflows/telemetry-feedback.yml`](../.github/workflows/telemetry-feedback.yml) runs that job on a schedule after importing recent Actions runs.
