# Multi-Agent Mini-Team: Implementation Plan

## Project Goal

Build a small team of three agents: one that writes code, one that writes and runs tests, and one that handles review. Ultimately, use an evaluation suite to answer one question: where is a multi-agent setup actually better than a single agent, and is the extra cost worth it?

Suggested start time: Thursday, Dec 3 at 2:00 PM. Estimated total effort: two to three weeks of spare time.

## Preparation

- Pick the language you know best—Python or TypeScript—and use it consistently for all subsequent code.
- Prepare a single model's API key; one is enough at first—do not mix multiple models right away.
- Initialize an empty code repository and commit with Git from day one so you can inspect every change later.
- Prepare a log file that records each agent call's input, output, latency, and cost. The entire evaluation depends on it.

## Step 1: Define a Small Task Scope (~half day)

**Goal:** Choose a class of small, easily verifiable tasks as the benchmark problems for the whole project.

**How to do it:**

1. Standardize the task format: given a plain-language specification, produce a working command-line utility.
2. Start by writing ten such specifications, ranging from simple to medium difficulty. Examples: word frequency counter for a text file; CSV-to-JSON converter; batch file renamer; date-based folder archiver; simple todo CLI.
3. Pair each specification with several manually authored acceptance criteria—for example, exact inputs and expected outputs. These serve as the grading ground truth later.
4. Set aside three tasks for debugging and keep the other seven for final evaluation to avoid overfitting during iteration.

**Done criteria:** You have ten specifications plus acceptance criteria, and you have hand-implemented each one to confirm they are feasible.

## Step 2: Build the Coder Agent First (~2–3 days)

**Goal:** Use a single agent to turn a specification into a code file and get the simplest closed loop working first.

**How to do it:**

1. Write a function that takes a specification string, produces the code file content, and saves it to disk.
2. State clearly in the prompt: language, file layout, no extra explanation, output code only.
3. Give it a file-writing tool rather than having it paste code in prose for you to parse; this is much more reliable.
4. Run each of the three debug tasks a few times, observe where it makes mistakes, and note recurring failure modes.
5. Preserve this single-agent version separately—it serves as the baseline control in the final evaluation.

**Done criteria:** Given a specification, a single command generates runnable code, and at least two of the three debug tasks run successfully.

## Step 3: Add the Tester Agent (~3 days)

**Goal:** Have a second agent write tests from the specification, actually execute them, and feed failures back to the coder agent to form the first fallback loop.

**How to do it:**

1. The tester agent only sees the specification—never the coder agent's implementation—so its tests remain independent.
2. Give it two tools: write test files, and run tests and return the results.
3. When tests fail, pass the raw error output back to the coder agent so it can revise and retry.
4. Always set a max retry limit—start with three rounds; once reached, stop and mark as failed so it never loops indefinitely.
5. Record how many rounds each task took and whether it passed; this is core evaluation data.

**Done criteria:** You can observe a complete cycle—buggy code written, caught by tests, automatically fixed, and finally passing—with every round recorded in the logs.

## Step 4: Add the Reviewer Agent (~3 days)

**Goal:** Add a third agent dedicated to finding flaws, adding another quality gate beyond passing tests.

**How to do it:**

1. The reviewer agent reads the specification, the code, and the test results together; it only points out issues and never edits code directly.
2. Have it inspect against a fixed checklist: any bugs, unhandled edge cases, clear naming and structure, and whether tests cover every item in the specification.
3. Make its output structured, tagging each issue with severity; only severe issues should bounce back to the coder agent.
4. Cap total rounds across the whole pipeline—for example, at most five rounds combined across coding, testing, and review—and stop as failed if exceeded.
5. Watch out for nitpicking; if it rejects every run, tighten the criteria in its prompt.

**Done criteria:** All three agents run a task to completion automatically, logs show what each role produced, and there are no infinite loops.

## Step 5: Write the Evaluation and Compare Against the Single Agent (~3–4 days)

**Goal:** Answer with data whether multi-agent is worth it.

**How to do it:**

1. Run both the single-agent and multi-agent versions across all ten tasks (the seven held-out tasks plus the three debug tasks).
2. Run each task on each version at least three times; model outputs are stochastic, so a single run is not trustworthy.
3. Record four metrics: first-pass rate, final pass rate, average revision rounds, and total cost (including wall-clock time and API spend).
4. Inspect every failed case one by one and categorize it: misunderstood specification, bad test, or overly strict review.
5. Write a one-page conclusion: which task types benefit from multi-agent, how much pass rate improved, how much extra it cost, and whether it is worth it.

**Done criteria:** You have a comparison table and a one-page conclusion that clearly articulate the advantages and costs of multi-agent execution.

## Follow-Up Experiment: Mixed Models for Cost Savings

**Goal:** Verify whether using a strong model for coding and cheaper models for the other roles can cut cost substantially while keeping pass rate roughly flat.

**How to do it:**

1. Prepare three configurations: strong model everywhere; strong coder with medium tester and reviewer; strong coder with medium tester and cheap reviewer.
2. Have the cheap model compress long logs and error traces into short summaries before passing them to the strong model, reducing input tokens for the strong model.
3. Run all ten tasks at least three times per configuration and log first-pass rate, final pass rate, average rounds, and total cost.
4. Pay close attention to the reviewer agent: as the model gets weaker, does it start missing real bugs or rejecting good code?
5. If pass rate drops only slightly while cost drops substantially, adopt the mixed setup; if pass rate drops noticeably, upgrade the reviewer back to a stronger model.

**Done criteria:** You have a comparison table across all three configurations and can state clearly which role is most cost-effective on a cheap model.

## Step 6: Add a Router Agent for Automatic Model and Reasoning-Effort Selection (~3–4 days)

**Goal:** Place a cheap triage agent up front to judge task difficulty first, then pick which models and reasoning effort levels to use downstream.

**How to do it:**

1. The triage agent uses the cheapest model and does only one thing: read the task and output a difficulty tier (`easy`, `medium`, `hard`) plus a one-sentence reason.
2. Define one preset per tier. `easy`: single cheap model, no deep reasoning. `medium`: strong coder, medium tester and reviewer. `hard`: strong models throughout, high reasoning effort on the primary agent.
3. Add an escalation mechanism: if a cheap preset fails twice, automatically retry with a stronger preset and log the escalation reason.
4. Calibrate the triage agent: test it on ten tasks whose difficulty you already know, paying special attention to whether hard tasks are misclassified as easy.
5. Compare three strategies on pass rate and total cost: all-strong, fixed mixed preset, and automatic routing.

**Done criteria:** Routing approaches all-strong pass rates at noticeably lower cost, and you can explain which task categories triage tends to misclassify.

## Implementation Blueprint: Hybrid Setup with Subscription CLIs and APIs

**Context:** You have Grok and Gemini subscriptions accessible via CLI (Grok CLI, Antigravity's `agy`), plus API balances for MiniMax, DeepSeek, and GLM. The idea is to let subscription CLIs handle whole-block roles requiring strong capability, while APIs handle cheap chores and controlled baselines.

### 1. Unified Interface Layer (Day 1)

1. Write one unified function, such as `run_agent(role, prompt, workdir)`, backed by two backends: an API backend and a CLI backend.
2. Use an OpenAI-compatible interface for the API backend; switching models only requires changing `base_url` and model name, which works for MiniMax, DeepSeek, and GLM.
3. Invoke the CLI backend via subprocess, e.g., `agy -p` with the prompt and `--output-format json` for easy parsing.
4. Put the mapping of "which role uses which backend and model" into a config file instead of hardcoding it, so Steps 5 and 6 can swap configurations without editing code.
5. Keep API keys in environment variables—never commit them into code or the repository.

### 2. Verify Headless CLI Execution First (~half day)

1. Test `agy -p` from a script with a minimal prompt (e.g., asking it to reply `OK` only) to confirm you get output and a clean exit.
2. Users have reported that `agy -p` can hang when stdout is redirected, so always enforce a timeout—and consider an idle timeout that kills the process if no output arrives for N seconds.
3. If it does hang, update `agy` first; if it still hangs, consider community headless bridge tools or invoking via a pseudo-terminal (PTY).
4. I have not verified Grok CLI's non-interactive mode—confirm yourself whether it supports "one prompt, output result, exit". If not, keep Grok as a chat-based plan reviewer rather than putting it in the automated pipeline.

### 3. Working Directory Isolation and Permissions (~half day)

1. Create a brand-new temporary directory per task, run `git init` inside it, and point the CLI's working directory there so it never touches your real projects.
2. Headless mode has no human clicking confirmation prompts, so configure permission modes up front—relax permissions only inside the temporary directory and keep defaults everywhere else.
3. Never place credentials or personal files inside the temporary directory.
4. Save a directory snapshot after each task finishes so failed evaluations can be inspected later.

### 4. Logging and Cost Tracking (Day 1)

1. Log per call: task ID, role, backend, model, input/output tokens, elapsed time, exit code, and retry count.
2. For API calls, read token counts from the API response usage fields. For `agy`, use `stream-json` output to observe tool calls and token usage.
3. Subscriptions are flat monthly fees and cannot be converted into a clean per-call dollar figure. Compare subscription calls by tokens, latency, and quota consumed, and convert only API calls into dollar cost—keep the two cost columns separate instead of adding them together.
4. Catch quota exhaustion and rate limits, back off and retry, and record rate-limit events in the log.

### 5. Recommended Starting Configuration (Initial Hypothesis to Verify by Evaluation)

1. Coding: start with the strongest model in `agy`. If it is unstable or quota is tight, fall back to whichever of DeepSeek or GLM codes better.
2. Testing: use DeepSeek or GLM APIs—low cost and frequent calls.
3. Review: try to use a model from a different vendor than the coder—for example, Gemini for coding and Grok or DeepSeek for review. Different model families have different blind spots, so cross-checking catches more issues. *(Note: respect each provider's Terms of Service—keep consumer OAuth subscriptions on official interfaces rather than unauthorized third-party harnesses, avoid multi-account rotation, and never use any model's outputs to train or distill another model.)*
4. Log summarization and task triage: use the cheapest model from MiniMax or GLM.
5. Run CLI calls sequentially rather than concurrently to avoid hitting rate limits.

### 6. Controlled Experiment Design

1. Config A: all API models.
2. Config B: `agy` for coding, APIs for everything else.
3. Config C: `agy` for coding, Grok CLI for review, APIs for testing and summarization.
4. Run all ten tasks at least three times on each configuration, comparing first-pass rate, final pass rate, average rounds, elapsed time, and token usage.
5. Let the data decide Step 6's routing rules: which task categories actually justify spending strong subscription model quota.

### 7. Risks and Precautions

1. Terms of service vary across providers regarding automated batch usage of subscriptions—check them before running at scale to avoid account restrictions.
2. CLI versions update frequently and headless behavior may change; record the exact CLI version you used.
3. CLIs run their own agent loops and behave less predictably than raw API calls, so evaluation metrics may have higher variance—run multiple trials per task.
4. Never execute model-generated commands directly in your real environment; run them only inside temporary directories.

### 8. Suggested Execution Order

1. Day 1: unified interface layer plus config file; wire up one API model first.
2. Day 2: verify headless `agy` execution and integrate the CLI backend.
3. Day 3: directory isolation, permission settings, and logging.
4. Afterward: return to Steps 1–5 and run the controlled experiments across Configs A, B, and C.

## Wrap-Up and Next Steps

- Keep code, logs, evaluation data, and conclusions together in the same repository, and write a brief summary README.
- In your retrospective, focus on three questions: which step failed most often, whether the fallback loop actually helped, and what flaws exist in the benchmark itself.
- Once finished, you can move on to the other three projects on your todo list, or re-run this harness with harder tasks or different models.
