# Harness

Shared Claude Code runtime for the factory. Roles sit on top of it. The protocol in [../protocol/](../protocol/) says what each signal means. This directory says what a process is allowed to run.

| Piece | Where | What a checkout uses it for |
|---|---|---|
| Permissions and the hook | [claude/settings.json](claude/settings.json) | What a headless run may start, and the seatbelt |
| Authority hook | [scripts/guard_authority.py](scripts/guard_authority.py) | Blocks merges, force-pushes, secret reads, and writes to the hook itself |
| MCP | [mcp/mcp.json](mcp/mcp.json) | GitHub only. The token stays in `GITHUB_TOKEN` |
| Headless runs | [scripts/claude-headless.sh](scripts/claude-headless.sh) | `claude -p` for one role, with a spend ceiling |
| Schedules | [scripts/install-schedule.sh](scripts/install-schedule.sh) | Optional cron that lists work. It does not call a model unless a job sets `"run": true` |
| Escalation | [escalation.md](escalation.md) | The brief a person has to answer |

Open the factory in Claude Code from the repository root. `.claude/settings.json`, `.mcp.json`, and `.claude/agents/` point at the files here and in [../agents/](../agents/).

```bash
export GITHUB_TOKEN=...          # only if you turn on the GitHub MCP server
./harness/scripts/claude-headless.sh --dry-run --agent triage --prompt-file harness/prompts/triage.md
./harness/scripts/install-schedule.sh --print
```

A `HALT` file in the repository root stops headless runs. Remove it to resume.

`scripts/claim`, `scripts/release`, and `scripts/run-gates` live in [../scripts/](../scripts/) because they are the factory's own commands, not the Claude process wrapper.

The old delivery-team installer is not part of this factory. Copy the agents and the protocol into a product repo, or work in this one. Do not add a second tracker.
