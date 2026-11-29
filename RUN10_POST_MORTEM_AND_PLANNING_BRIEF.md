# Run 10 Post-Mortem & Strategic Planning Brief: Gemma 4 Developer Agent

> **Target Audience**: Frontier AI Model / Planning Architect  
> **Context**: Kaggle Gemma 4 Developer Agent Competition  
> **Date**: November 2026  
> **Workspace**: `d:\Kaggle\Gemma-4-Developer-Agent\`  
> **Notebook of Record**: `basselashraf/gemma-4-developer-agent-2` (Version 7)  

---

## Executive Summary

- **The Problem**: The latest evaluation run consumed **~10.4 hours** of GPU compute (37,440 seconds) on Kaggle (4× Nvidia L4), and the resulting submission scored **0.13** on the public leaderboard.
- **The Core Revelation**:
  1. **The submitted artifact was NOT the new candidate (`V10_clean40`)**. The candidate failed the statistical promotion gate on the dev subset (17/61 vs 18/61, net −1). By design, the harness fell back to packaging the incumbent **`V0_champion`** into `submission.zip`.
  2. **The 0.13 score is standard variance of the baseline, not a regression of a new architecture**. The exact `V0_champion` configuration has now been scored on the Kaggle public leaderboard four times:
     - Run 1 (Nov 02): **0.20** (~12/58 tasks)
     - Sub 58343141 (Nov 14): **0.13** (~7–8/58 tasks)
     - Sub 58403895 (Nov 15): **0.17** (~10/58 tasks)
     - Sub 58527314 (Nov 18): **0.13** (~7–8/58 tasks)
     - **Empirical Mean of Champion**: **~0.158** (~15.8% resolution rate).
  3. On the ~58-task public leaderboard hidden test set, a binomial distribution with $p \approx 0.16$ has standard deviation $\sigma = \sqrt{\frac{p(1-p)}{N}} \approx 4.8\%$ (~2.8 tasks). The delta between 0.13 and 0.20 is literally **3 to 4 tasks**. Run 1's "0.20" was merely the lucky upper tail of the baseline.
  4. Evaluating 61 tasks across 2 variants (= 122 task runs) was a massive waste of compute. Crucially, **19 of the 61 tasks (~31%) are completely unscoreable in Kaggle's offline environment** due to missing Python dependencies in the competition wheelhouse.

---

## 1. System Architecture & Constraints

### 1.1 Model & Runtime
- **Model**: `google/gemma-4/Other/gemma-4-31b-it-qat-w4a16-ct/2` (quantized INT4/W4A16 weights, ~31B parameters).
- **Execution Environment**: Kaggle BYOD container (`gcr.io/kaggle-private-byod/python@sha256:37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461`), 4× Nvidia L4 GPUs, strictly offline (`internet: false`).
- **Global Kernel Limit**: 12 hours wall-clock time per notebook run.
- **Per-Task Limits**:
  - `V0_champion`: 30 tool calls, 80 turns, 8 minutes wall-clock timeout, 240s per-tool timeout.
  - `V10_clean40`: 40 tool calls, 80 turns, 7 minutes wall-clock timeout, 120s per-tool timeout.
- **Harness Contract**: Declarative `agent.yaml` + `configs/sampling.yaml` + `eval_config.yaml` + `prompts/system.md`. The harness compiles these into tool schemas and driver loops; competitors cannot execute arbitrary Python harness wrappers.

### 1.2 Tool Registry
- **`V0_champion` (9 tools)**: `run_command`, `read_file`, `edit_file`, `write_file`, `get_status`, `submit_patch` + 3 Code Intelligence graph tools (`search_similar_code`, `get_code_neighbors`, `get_code_definitions`).
- **`V10_clean40` (6 tools)**: Minimal standard toolset without graph tools. Stripping graph tools eliminates Section 6 prompt injection by the competition driver, AST noise, and ~400 tokens of schema overhead per turn.

---

## 2. Run 10 Detailed Experimental Findings

Run 10 evaluated `V0_champion` vs `V10_clean40` in an interleaved task outer-loop (random order per task) across 61 tasks.

### 2.1 Aggregate Results Matrix (`matrix.csv`)

| Metric | `V0_champion` (Baseline) | `V10_clean40` (Candidate) | Difference / Notes |
|---|---|---|---|
| **Tasks Evaluated** | 61 | 61 | 122 total task executions |
| **Tasks Resolved (Raw)** | **18 / 61** (29.5%) | **17 / 61** (27.9%) | −1 task |
| **Tasks Resolved (Scorable Only)** | **18 / 42** (42.9%) | **17 / 42** (40.5%) | −1 task |
| **Empty Patches on Failure** | 13 | 7 | **V10 had 46% fewer empty patches** |
| **Mean Duration per Task** | 295.3 s (~4.9 min) | 310.7 s (~5.2 min) | V10 ~5% slower due to deeper searches |
| **Total Variant Wall Time** | 18,014 s (5.00 h) | 18,953 s (5.26 h) | Combined run: **10.27 hours** |
| **Net Wins (McNemar)** | — | **−1** (V10 won 1, V0 won 2) | Gate required $\ge +3, p \le 0.10$ |
| **Gate Decision** | Baseline Control | **FAILED** | Fell back to packaging `V0_champion` |

### 2.2 Paired Task Outcome Breakdown

Across the 61 tasks evaluated:
- **Both Resolved**: 16 tasks (identical performance).
- **Both Failed**: 42 tasks (68.9% of all tasks).
- **Divergent Tasks**: Only 3 tasks differed between the two configs:
  - `V0_champion` won **`fastapi_14419`** (V0 patch 1,022 chars in 29 calls; V10 patch 792 chars in 34 calls, failed test).
  - `V0_champion` won **`rich_3521`** (V0 patch 526 chars in 16 calls; V10 patch 427 chars in 16 calls, failed test).
  - `V10_clean40` won **`fastapi_15589`** (V10 resolved with 2,898 char patch in 24 calls; V0 failed with 1,969 char patch in 30 calls).

---

## 3. Failure Mode Root-Cause Analysis (The 42 Mutual Failures)

Deep triage of traces and evaluation logs reveals four distinct failure categories:

### 3.1 Category A: Environment Unscoreable (19 / 42 tasks, 45.2%)
**CRITICAL FINDING**: 19 tasks cannot be resolved by *any* agent because the evaluation environment itself lacks necessary testing packages:
- **13 tasks** (`fastapi`): Fail during `pytest` collection with:
  `ModuleNotFoundError: No module named 'inline_snapshot'`
- **3 tasks** (`fastapi`): Fail with:
  `ModuleNotFoundError: No module named 'dirty_equals'`
- **3 tasks** (`requests`): Fail with:
  `FixtureLookupError: recursive dependency involving fixture 'httpbin'`
*Implication*: 31% of the 61-task test suite was burned evaluating impossible tasks. These must be blacklisted from the dev benchmark immediately.

### 3.2 Category B: Wall-Clock Latency & Turn Exhaustion (5 / 42 tasks)
- **Symptom**: Tasks like `rich_3942`, `rich_3480`, `rich_4006`, `rich_4076`, `rich_3472` hit the 7–8 minute hard wall-clock timeout in only **6 to 15 turns**, submitting an empty patch.
- **Root Cause**: On INT4 quantized Gemma 31B, turn latency escalates from ~20s in early turns to ~50–70s in later turns. When `include_thoughts: true` is enabled, thought blocks remain in the message history, saturating the 14,336-token context compaction threshold and destroying prefix caching. 7 minutes only buys ~8–12 turns when thinking tokens bloat the history.

### 3.3 Category C: Exact Assertion & Regex Mismatches (6 / 42 tasks)
- **Symptom**: The agent correctly diagnoses the bug and writes the fix, but fails the verification test due to exact string/regex mismatches.
- **Example (`fastapi_15588`)**:
  - Expected: Regex `SSE 'id' must be a single line`
  - Agent output: `Value error, SSE 'id' must not contain newlines`
  - Test result: `AssertionError: Regex pattern did not match` (6 failed, 18 passed).
- **Example (`requests_7315`)**:
  - Test: `assert '//v:h' == a.request_url(p, {})`
  - Agent returned: `'/v:h'` (agent stripped leading slashes when the spec required preserving them).

### 3.4 Category D: Collection Errors & Packaging Regressions (12 / 42 tasks)
- **Symptom**: `test_exit_code = 2` (pytest collection / syntax error) rather than test assertion failure.
- **Example (`httpx_3672`)**:
  - Error: `AttributeError: module 'httpx' has no attribute 'Stream'. Did you mean: 'stream'?`
  - The agent modified `httpx` imports but omitted the public `Stream` alias from `__all__` / `__init__.py`.
- **Example (`rich_3296`)**:
  - Test: `assert Syntax.guess_lexer("banana.py", "import this") == "python"`
  - Agent returned: `'ipython'`.

---

## 4. Key Takeaways & Current Hypotheses

1. **Prompt Engineering has Saturated**:
   - Adding defensive prompt checklists (rules 1–10) bloated prompts to >6,000 chars, caused agent hesitation, increased per-turn prompt token overhead, and failed to improve resolution rates.
   - Trimming prompts (`CLEAN40_PROMPT` at 2,420 chars) cut empty patches from 13 to 7, but did not increase net task wins (−1 net).
2. **The 30-vs-40 Call Budget Dilemma**:
   - Raising the budget to 40 calls helped avoid premature cutoff on fast tasks, but if turn latency is 45s, a 40-call budget is purely theoretical because the 7-minute clock kills the task around call 10–14.
3. **The `include_thoughts` Lever is Untapped**:
   - Both `V0_champion` and `V10_clean40` had `include_thoughts: true`. This causes the message history to balloon with thousands of thinking tokens. Setting `include_thoughts: false` keeps per-turn reasoning enabled for generating tool calls, but strips previous turns' thinking tokens from subsequent turns' message history. This should drastically reduce turn latency and context bloat.
4. **Benchmark Inefficiency**:
   - Running 61 tasks per experiment is unsustainable (10.4 hours).
   - Once the 19 unscoreable tasks are purged, the true dev set has 42 tasks.
   - A stratified, high-discriminative subset of **15 to 20 scorable tasks** can evaluate variants in **~1.5 to 2.0 hours**, enabling rapid iteration.

---

## 5. Strategic Questions for the Frontier AI Model

Please structure recommendations around these key engineering dilemmas:

1. **Fast-Turn Architecture**:
   - Should we set `include_thoughts: false` in `agent.yaml`? What is the expected trade-off between loss of multi-turn reasoning continuity vs ~2x faster turn latency and KV cache prefix retention?
   - Should we clamp `thinking_budget` (e.g. from 4096 down to 1024 or 2048) to force concise action?
2. **Curated Fast Dev Benchmark**:
   - How should we select the optimal 15–20 scorable tasks across `fastapi`, `requests`, `rich`, and `httpx` to maximize correlation with hidden test set improvements while excluding environment-broken tasks?
3. **Overcoming Near-Miss Failures (Categories C & D)**:
   - How can we reliably guide quantized Gemma 31B to verify exact exception strings and package exports (`python -m compileall` / `python -c "import pkg"`) without injecting heavy prompt rules that cause hesitation?
4. **Promotion Gate Calibration**:
   - Given a 15-task scorable benchmark where the baseline resolves ~6–7 tasks, what is the optimal statistical gate threshold (net wins + sign-test alpha) to prevent false promotions without trapping valid candidates?
