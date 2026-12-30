---
name: pr-delivery
description: Deliver a Codex implementation through a pull request with independent Gemini review via agy. Use for Codex-led PR delivery, including fixes and final review of an existing PR.
---

# PR delivery in Codex

Follow the [delivery workflow](workflow.md) and the `pr_delivery` role assignment
in [routing.json](routing.json). The current Codex session owns implementation,
integration, tests and self-review. Use native Codex subagents for independent
work when useful. Keep overlapping edits and final decisions with the coordinator.

Use [review_pr.py](review_pr.py) for the independent review of the full remote
diff and repeat it on the final revision after changes. Keep external coding,
worker failover and the separate `/auto` workflow out of this route.

Respect narrower instructions such as review only, draft only, user-managed
merge or hold deployment. Check the applicable authorization before publishing,
merging or deploying. In the handoff distinguish test results, the agy verdict,
formal repository approvals, the actual merge and any production verification.
