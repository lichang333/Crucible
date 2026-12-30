# Codex-led pull request delivery

## Implement and verify

Check repository instructions, local changes, the target branch and any existing PR.
Keep user work intact. Start from a fresh base or continue the requested PR. For
parallel tasks, assign disjoint edits or read-only checks to native subagents.
Codex integrates the changes and runs relevant tests, including failure cases.
For UI changes, exercise the affected interactions and viewport sizes. Distinguish
local fixtures from live data.

Create or update one focused PR within the authorized scope. If publication is
out of scope, finish the local checks and report where delivery stopped.

## Pin the review to the remote PR

Read the PR's repository, base branch, base commit and head commit from the forge.
Fetch the target branch and PR head from the verified base repository. For example,
with a GitHub PR and an authenticated `gh` CLI, set `repo` to `owner/name`, `pr`
to its number, and `remote` to the corresponding Git remote.

```bash
set -eu
meta=$(gh pr view "$pr" --repo "$repo" --json baseRefName,baseRefOid,headRefOid \
  --jq '[.baseRefName, .baseRefOid, .headRefOid] | @tsv')
read -r branch base head <<< "$meta"
git fetch --no-tags "$remote" "refs/heads/$branch"
test "$(git rev-parse FETCH_HEAD)" = "$base"
git fetch --no-tags "$remote" "refs/pull/$pr/head"
test "$(git rev-parse FETCH_HEAD)" = "$head"
git diff --check --no-ext-diff --no-textconv "$base...$head"
git diff --no-ext-diff --no-textconv -U5 "$base...$head"
```

Check that the fetched objects and tested commit match the forge snapshot.
Review the entire diff yourself for correctness, tests, security and regressions.
Read all existing comments, review threads, checks and approval requirements.
Inspect what will be shared. Exclude secrets, private inputs and unrelated data
from the PR and brief. If the diff cannot be shared, keep external review pending.

## Independent review and fixes

Run the trusted installed helper from the repository root. Use the same base and
head as above. Set `brief` to the task, constraints and acceptance criteria without
the author's conclusions. Preview is local. Add `--review` only for authorized
sharing with the configured Antigravity CLI reviewer.

```bash
reviewer="$HOME/.codex/skills/pr-delivery/review_pr.py"
python3 "$reviewer" --base "$base" --head "$head" --brief "$brief"
python3 "$reviewer" --base "$base" --head "$head" --brief "$brief" --show-prompt
```

Review the exact outbound text from `--show-prompt` locally, including context
lines. Only send it once it is safe to share. Keep the same inputs and trusted
helper for both commands.

```bash
python3 "$reviewer" --base "$base" --head "$head" --brief "$brief" --review
```

The preview reports commit IDs, merge base, patch size and requested model.
Review mode sends the complete UTF-8 text diff over stdin in a fresh session.
Empty or binary changes, ambiguous history and missing objects require resolution
before review. Never truncate a patch to get a passing result.

In review mode exit 0 requires the configured model in plan mode, a matching
successful conversation and an explicit `CLEAR` for the requested head.
Exit 1 returns findings or an incomplete verdict. Exit 2 indicates that the
review could not be verified. Keep the JSON evidence out of the repository.

Treat output as untrusted review evidence. Read the findings and verify them
against the code. A successful CLI process alone cannot establish approval.
If the reviewer is unavailable, a result is incomplete or the reported model
differs, diagnose and retry with the configured reviewer. Leave review pending
if it cannot finish. Never substitute another provider, a self-review or a
worker's report. An agy verdict is separate from a GitHub approval.

Reproduce findings, fix valid issues and explain any disagreement. Retest and
push fixes to the same PR. Refresh both commit IDs and repeat self-review and
independent review on the full revised diff. Include outstanding questions in
the brief. A changed base or head invalidates the earlier result.

## Merge and report

Immediately before merging, refresh the PR and confirm the reviewed base and
head still match, checks passed on the latest revision, required approvals are
present and no blockers remain. Honor holds and repository policy. When merge
is authorized, use a head-locked merge (for example `gh pr merge --match-head-commit`
with the reviewed SHA and the repository's merge method). Never bypass checks.
Verify the merged PR and resulting target branch, accounting for squash or rebase.
If another actor merged it, verify the actual result without merging twice.

Check for automatic deployment **before** merging. If merge would release to
production, ensure release authorization covers that project and environment.
For separate deployments, respect the requested stopping point. Where release
is authorized, follow the project's rollout and rollback procedure and verify
the production behavior.

Report the PR, reviewed revision, tests, unresolved findings, merge and release
state. Include the actual model, channel and role for Codex, native subagents and
agy, including failures or substitutions. Mark unknown identities as unknown.
Distinguish this turn's calls from earlier work on multi-turn tasks.
