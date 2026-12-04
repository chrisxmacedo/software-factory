# When something fails

The signal is the whole status change. Do not keep a parallel note of the failure.

| What failed | Label | Who |
|---|---|---|
| Local or pull-request gate on a feature branch | `gates-failed` | implementer fixes that feature branch |
| Gate on `release-rc-*` | `gates-failed` | implementer fixes that release branch, then the orchestrator merges it into `ci` once the gates are green |
| Reviewer finds an unmet criterion | `in-progress` | implementer, with the criterion named in the pull request comment |
| The issue cannot be completed from its text | `needs-human` | escalation writes one `Brief:` and stops |
| Smoke on `main` is red | a new issue, `needs-triage` | a person opens it. An agent does not revert `main` |

Do not delete the failing test to make the command exit 0. Do not weaken an assertion unless the acceptance criterion changed and a person edited the issue.
