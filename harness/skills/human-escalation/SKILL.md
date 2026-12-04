---
name: human-escalation
description: >
  Write a Brief comment on an issue labelled needs-human, then stop. Use
  before treating a blocker as decided.
---

# Human escalation

Read [escalation.md](../../escalation.md) and [protocol/signals.md](../../../protocol/signals.md).

Write a brief when the issue is `needs-human` and no comment starts with `Brief:`.

Do not decide when any of these are true:

- The acceptance criteria contradict each other.
- A check is red and the log does not say what failed.
- The next step would merge, retarget `main`, or change a label you are not allowed to change.

A brief states the question, the facts you actually have, and the decision you are not making. It is a comment on the issue. It is not an approval.
