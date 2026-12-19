# Gemma 4 Developer Agent Competition

## Status

- Workspace: `Gemma-4-Developer-Agent/`
- Kaggle notebook published: [Gemma 4 Developer Agent](https://www.kaggle.com/code/basselashraf/gemma-4-developer-agent)
- Local notebook source: [Gemma-4-Developer-Agent.ipynb](./Gemma-4-Developer-Agent.ipynb)
- Baseline Run 1 confirmed on public leaderboard with score **0.20**.
- Run 2 (PRISM-v1) scored **0.17**. Failure modes: graph tool context bloat, synthetic repro script traps, 8k output token bottleneck.
- Run 3 (PRISM-v2) scored **0.15**. Comprehensive post-mortem identified 4 critical regressions:
  1. Contradictory Graph Tool Advertisement: `agent.yaml` still declared graph tools, triggering the harness to inject Section 6 ("Code Intelligence Tools") into user prompt despite prompt saying "never use them", and bloating KV cache schemas.
  2. Latency Bottleneck: Expanding `max_output_tokens` to 16,384 inflated turn latency and KV cache footprint, causing tasks to time out under the 8-minute cap and 12-hour global window.
  3. Heredoc Escaping Failures: Asking INT4 Gemma to author nested bash-heredoc python replacement scripts caused syntax and escaping exceptions.
  4. Loss of Decisive Action Heuristics: Removing pragmatic tie-breaking rules caused the agent to hesitate and stall before editing.
- Run 4 (APEX-Clean Architecture) scored **0.18**. Recovered most of the PRISM regression (+0.03 vs Run 3) but still **0.02 under the Run 1 champion**.
- Run 5 (paired A/B auto-promotion) scored **0.12**. The notebook auto-selected `V0_sample`, the official sample submission, over APEX by a one-task margin on a 7-task subset. The scored zip is byte-identical to that sample variant (submission `58240589`, SHA-256 `711b1a...`). It reintroduced the Run 2/3 regressions: graph tools, a `code_analyzer` sub-agent, 16,384 output tokens, and scratch-file repro scripts. See "Run 5 post-mortem" below.
- Run 6 (champion + four candidates) completed on Kaggle but **failed its promotion gate**: no candidate beat the exact 0.20 champion by the required +3 tasks. The notebook correctly wrote `submission_gate_failed.zip`, not `submission.zip`, so nothing was submitted. See "Run 6 post-mortem" below.
- **Current best remains Run 1 (0.20)**; its exact zip is recoverable from Kaggle submission `57918661` (verified locally: 9 tools including 3 graph tools, 8192 output / 4096 thinking, 30 calls / 80 turns, no sub-agent, 4,246-char prompt).
- Standing across all scored runs: 0.20 / 0.17 / 0.15 / 0.18 / 0.12. Four of five configs landed below the Run 1 champion, and the 0.12 is the official sample control, so the custom-prompt line has still produced no net gain.
- Run 7 executed on Kaggle 2026-11-12 (kernel version 10, status `COMPLETE`) and **failed its promotion gate again**: `V0_champion` 5/13, `V5_repair` **6/13**, `V7_budget` 4/13. No candidate reached the required +3, so the notebook wrote `submission_gate_failed.zip` (2,909 B, the 0.20 champion) and **no `submission.zip`**.
- Run 8/9 executed on Kaggle (`gemma-4-developer-agent-2`, 31 tasks across 4 variants): `V0_champion` **10/31**, `V0_replicate` **10/31**, `V8_repair30` **9/31**, `V9_think8k` **8/31**. Gate failed by design; `submission.zip` preserved `V0_champion`.
- Leaderboard submissions with `V0_champion`:
  - Run 1 (submission `57918661`, 2026-11-02): **0.20** (~26/129 tasks, ~12/58 public LB tasks)
  - Submission `58343141` (2026-11-14): **0.13** (~17/129 tasks, ~8/58 tasks)
  - Submission `58403895` (2026-11-15): **0.17** (~22/129 tasks, ~10/58 tasks)
  - Submission `58527314` (2026-11-18): **0.13** (~17/129 tasks, ~8/58 tasks)
  - The mean performance of the exact champion on the hidden set is **0.158** (~15.8% resolution rate), revealing that 0.20 was the high-variance tail of the baseline.
- **Standing across all scored runs**: 0.20 / 0.17 / 0.15 / 0.18 / 0.12 / 0.13 / 0.17 / 0.13. Prompt engineering and extended thinking have saturated against the 8-minute per-task wall clock and 31B INT4 latency.

## Competition snapshot

The goal is to post-train or configure a Gemma 4 agent that resolves real Python software-engineering tasks. The agent must inspect a repository, make a patch, and pass the verification tests. The public package describes 129 development tasks from FastAPI, Requests, Rich, and HTTPX; the final evaluation uses a hidden task set.

The required submission is a `submission.zip` with a root `agent.yaml`. The score is the fraction of hidden tasks whose generated patch passes verification.

## Experiment Log

| Run | Agent change | Model | Public Score | Notes |
|---|---|---|---|---|
| 1 | Baseline Budget-Aware Agent (30 calls / 80 turns, 8m cap) | `gemma-4-31b-it-qat-w4a16-ct` | **0.20** | Derived from community starter template; established baseline. Exact zip recovered as submission `57918661`. |
| 2 | PRISM-v1: Graph-First + Two-Anchor + Epistemic Probe | `gemma-4-31b-it-qat-w4a16-ct` | **0.17** | Regressed due to graph tools context saturation, `/tmp/repro.py` authoring hallucinations in INT4, and 8k token limit cutoffs. |
| 3 | PRISM-v2: Bounded grep + In-Situ pytest + 16k tokens + Python heredoc fallback | `gemma-4-31b-it-qat-w4a16-ct` | **0.15** | Regressed further: graph tools remained declared in `agent.yaml` causing prompt contradiction; 16k output tokens caused latency timeouts; Python heredoc escaping errors in tool calls. |
| 4 | APEX-Clean: 6-tool minimal registry + 3k thinking / 8k output + native 3-tier matcher + action-biased heuristics | `gemma-4-31b-it-qat-w4a16-ct` | **0.18** | Best non-champion result: graph prompts suppressed, turn latency restored. Still 0.02 below Run 1. |
| 5 | Paired A/B harness, auto-promoted `V0_sample` (official sample) | `gemma-4-31b-it-qat-w4a16-ct` | **0.12** | Auto-selected the sample over APEX by 1 task on 7 tasks; 16k output + graph tools + `code_analyzer` sub-agent. See "Run 5 post-mortem". |
| 6 | Exact 0.20 champion + `V1_nothink` / `V2_budget` / `V3_nograph` / `V4_combo` | `gemma-4-31b-it-qat-w4a16-ct` | not submitted | Gate failed: champion 5/13, candidates 5/5/4/4. No candidate reached +3 tasks. See "Run 6 post-mortem". |
| 7 | Exact 0.20 champion + `V5_repair` / `V7_budget` | `gemma-4-31b-it-qat-w4a16-ct` | not submitted (champion held at 0.20) | Gate failed by design: champion **5/13**, `V5_repair` **6/13** (+1), `V7_budget` 4/13. Wrote `submission_gate_failed.zip` = 0.20 champion. See "Run 7 post-mortem". |
| 8 | Headroom gate + V6_repair2 (sub 58343141) | `gemma-4-31b-it-qat-w4a16-ct` | **0.13** | Gate failed; fallback packaged V0_champion (SHA-256 `67ede5...`). Scored 17/129 tasks on hidden set. |
| 9 | 31-task paired eval: V0_champ / V0_rep / V8_repair30 / V9_think8k (sub 58403895) | `gemma-4-31b-it-qat-w4a16-ct` | **0.17** | Gate failed (champ 10/31, rep 10/31, V8 9/31, V9 8/31). Fallback packaged V0_champion. Scored 22/129 on hidden set. |
| 10 | Clean 6-Tool + 40-Call Decoupled Budget + Lean Prompt (`V10_clean40` vs `V0_champion`, 61 tasks) (sub 58527314) | `gemma-4-31b-it-qat-w4a16-ct` | **0.13** | Gate failed (champ 18/61, V10 17/61, net -1). Fallback packaged V0_champion. Scored ~8/58 on hidden set. See [RUN10_POST_MORTEM_AND_PLANNING_BRIEF.md](./RUN10_POST_MORTEM_AND_PLANNING_BRIEF.md). |
| 11 | Frontier Architecture + `include_thoughts: false` + Curated 16-Task Benchmark (`V11_frontier` vs `V0_champion`) (Kaggle v9, COMPLETE) | `gemma-4-31b-it-qat-w4a16-ct` | not submitted (gate failed) | Gate failed by design: V0 6/16 scorable, V11 5/16, net −1, p=1.000, empty_delta +2. See "Run 11 post-mortem" below. |
| 12 | `V12_fast1024` (`thinking_budget: 1024`, `include_thoughts: true`, 6 tools, 40 calls / 8m / 90s) vs `V0_champion` (32 tasks) | `gemma-4-31b-it-qat-w4a16-ct` | not submitted (gate failed) | V12 **13/27** scorable vs V0 **11/27** (+4 wins, −2 losses, net +2, p=0.344, empty_delta +1, slowdown 1.20x). Gate failed; fell back to `V0_champion`. See "Run 12 post-mortem". |
| 13 | `V13_fast1024` (Run 12 + ban repro `write_file`, anti-loop, call-16 edit deadline, 32 scorable tasks) vs `V0_champion` | `gemma-4-31b-it-qat-w4a16-ct` | 0.15 (priv 0.13) | V13 **14/29** scorable vs V0 **13/29** (+1 win `rich_3777`, 0 losses, p=0.500, empty_delta −1, slowdown 0.94x). Sub `59168059`. |

## Final Competition Results (Archived 2026-12-19)

The competition has concluded. While we did not place in the medal zone on the competition leaderboard, the public Kaggle notebook **[Gemma 4 Developer Agent](https://www.kaggle.com/code/basselashraf/gemma-4-developer-agent)** earned **40+ upvotes and a Bronze Medal**, and **Submission #8 / Version 8 (Run 10, `58527314`)** achieved our **best private leaderboard score of 0.18**.

| # | Submission ID | Date | Experiment | Public LB | Private LB |
|---|---|---|---|---|---|
| 1 | `57918661` | 2026-11-02 | Run 1: `V0_champion` | **0.20** | 0.13 |
| 2 | `58032973` | 2026-11-05 | Run 2: PRISM-v1 | 0.17 | 0.12 |
| 3 | `58094639` | 2026-11-07 | Run 3: PRISM-v2 | 0.15 | 0.13 |
| 4 | `58137051` | 2026-11-08 | Run 4: APEX-Clean | 0.18 | 0.13 |
| 5 | `58240589` | 2026-11-11 | Run 5: `V0_sample` | 0.12 | 0.13 |
| 6 | `58343141` | 2026-11-14 | Run 8: Headroom gate (`V0_champion` fallback) | 0.13 | 0.13 |
| 7 | `58403895` | 2026-11-15 | Run 9: 31-task eval (`V0_champion` fallback) | 0.17 | 0.12 |
| **8** | **`58527314`** | **2026-11-18** | **Run 10 / Version 8 (`V10_clean40` vs `V0_champion`)** | **0.13** | **0.18** |
| 9 | `59052522` | 2026-11-28 | Run 12: `V12_fast1024` vs `V0_champion` | 0.18 | 0.13 |
| 10 | `59168059` | 2026-11-30 | Run 13: `V13_fast1024` vs `V0_champion` | 0.15 | 0.13 |

### Post-Competition Cleanup
- Updated main public Kaggle notebook (`basselashraf/gemma-4-developer-agent`) to display Version 8 (Run 10, best private score 0.18).
- Published full competition archive to GitHub: `https://github.com/Bassel1000/Gemma-4-Developer-Agent`.
- Deleted secondary private notebook `basselashraf/gemma-4-developer-agent-2`.

### Run 4 analysis (0.15 -> 0.18, still below 0.20)

- **Signal size**: 129 tasks => ~0.78 pp per task. 0.20 vs 0.18 is ~2.5 tasks; individual deltas under ~4 tasks are inside single-submission noise. The *direction* (3 of 4 configs below baseline) is the real finding, not any one delta.
- **Likely binding constraint is turns, not tokens**: the APEX run caps at 28 tool calls / 8 min (earlier runs used 30-32 calls). At ~30-60 s per turn (INT4 31B + multi-thousand-token thinking + long prompt), 8 min buys roughly 8-16 turns. Anything that lengthens the prompt or the thinking block directly subtracts turns, and a task with zero edits scores 0.
- **Untested lever — `include_thoughts: true`** (used in all four runs): keeps `Part(thought=True)` in the message history, so history grows every turn, pushes the 14,336-token compaction threshold, and defeats prefix caching. `include_thoughts: false` still enables per-turn reasoning while stripping thoughts from history.
- **Prompt length**: Run 1's prompt is now recovered from submission `57918661` (4,246 chars; 9 tools including 3 graph tools, 8192 output / 4096 thinking, 30 calls / 80 turns, no sub-agent). It should be the `V4_champion` candidate, not a missing prerequisite.
- **Do not tune against one aggregate number**: a 12-15 task stratified subset scored in the Kaggle notebook gives per-task pass/fail plus trajectories, which is a far cheaper signal than a full submission.
- Run 5 (paired A/B harness) executed on Kaggle; the auto-promotion picked the wrong variant. See "Run 5 post-mortem" below.

## Run 5 - paired A/B harness (executed: 0.12)

The notebook is now an experiment harness, not a single-config packager. It evaluates four variants over **one fixed, stratified subset** of the published tasks, in one session, on one hardware configuration, with one standardized evaluation budget, then packages the selected variant as `submission.zip`.

| Variant | Model | Prompt | Thinking / output | `include_thoughts` | Lever under test |
|---|---|---|---|---|---|
| `V0_sample` | 31B | official `sample_submission` | its own | its own | control |
| `V1_apex31` | 31B | APEX (5,326 ch) | 3072 / 8192 | true | reproduces 0.18 locally |
| `V2_lean31` | 31B | lean (2,299 ch) | 1024 / 8192 | false | prompt + thought-history overhead |
| `V3_lean12` | 12B | lean (2,299 ch) | 1024 / 8192 | false | turns per minute vs capability |

`V1` vs `V2` isolates prompt/thinking overhead; `V2` vs `V3` isolates model size. All four share `28 calls / 8 min / 240 s timeout / 60 turns`, so budget can never be the hidden variable.

Knobs: `TASKS_PER_REPO` (default 2 -> 8 tasks), `STOP_AFTER_MINUTES`, `PROMOTE` (default `auto`; fallback `V2_lean31` only when no measurements exist). The run prints an aggregate table and a per-task pivot, and writes `results/matrix.csv` for offline comparison.

Notebook generator: [scripts/build_notebook.py](./scripts/build_notebook.py) -> [Gemma-4-Developer-Agent.ipynb](./Gemma-4-Developer-Agent.ipynb). Validated locally: all 8 code cells compile, variant YAML/zip generation and adapter stripping verified offline.

- **V6 post-push issue resolved**: Initial push failed at cell 1 because local `kernel-metadata.json` lacked the competition BYOD `docker_image` (`gcr.io/kaggle-private-byod/python@sha256:9a6bcfda...`), causing execution in Kaggle's default Python 3.13 image where `/kaggle/input/datasets/metric/...` was unmounted (0 wheels found).
- **V7 fixes landed**:
  1. Restored official competition BYOD container tag in `kernel-metadata.json`.
  2. Made `WHEELHOUSE_DIR`, `DATA_DIR`, and `MODEL_PATH` discovery robust to both BYOD and standard Kaggle mount structures with case-insensitivity.
  3. Added safe fallback to `V2_lean31` in promotion cell to ensure `submission.zip` is always produced cleanly.
  4. Pushed V7 to Kaggle for paired subset evaluation.

### Run 5 post-mortem (0.12, 2026-11-11)

**What was submitted.** Competition submission `58240589` is byte-identical (SHA-256 `711b1ae3917d00c1ee3dfe1d73839999d0d401604735381841e83ef3f2d4bfe5`) to the notebook's `promote_src/V0_sample` output. It is the official sample agent, not APEX and not the Run 1 champion.

**Why it was selected.** The 7-task A/B produced `V0_sample` 3/7, `V1_apex31` 2/7, `V2_lean31` 1/7, `V3_lean12` 2/7. V0's entire margin was one task (`fastapi_11194`); V0 and V1 solved the same two rich tasks and failed the same four tasks. On 7 tasks, 3/7 has a 95% interval of roughly 10-82%, so the subset cannot statistically distinguish 0.12 from 0.18/0.20. The notebook printed "7 tasks is a coarse instrument. Promote only on a clear margin" and then auto-promoted anyway, because the selector maximizes raw `resolved` and has no margin gate.

**What was wrong with the promoted config.**
- `V0_sample` is the official sample: 3 graph tools + an `agent_tool` `code_analyzer` sub-agent, `max_output_tokens: 16384`, `thinking_budget: 4096`, `include_thoughts: true`, 28 calls / 60 turns.
- The sample prompt recommends `search_similar_code` before grep and does not ban scratch files in `/workspace`. Traces show 13 `write_file` calls for repro scripts (`reproduce_issue.py`, `repro.py`, `verify_fix.py`); APEX made zero. `fastapi_11355` exhausted its tool budget with no changes and submitted a 559-char panic patch.
- Per-task prompt usage was 102k-341k tokens with 0 cached tokens; per-turn prompts peak at ~15.4k, above the 14,336-token compaction threshold. The 16k output cap is the same lever that took Run 3 to 0.15; the graph/sub-agent bundle is the Run 2 lever that took it to 0.17. Stacking both plus the sample prompt produced 0.12.

**Why the local win did not transfer.** The A/B ran 7 of 129 tasks in a subprocess sandbox, not the official Docker/hidden set, and the 0.20 champion was never a candidate. A one-task margin on a 7-task dev subset is not evidence against a 0.20 submission. The 0.12 is a real ~10-task drop, but the experiment never measured the tasks where the sample prompt, 16k output, and sub-agent overhead fail.

## Run 6 - champion + targeted candidates (executed, gate failed)

**Question.** Can any of four targeted changes beat the exact 0.20 champion on a fixed random stratified subset of the 129 dev tasks, with a margin large enough to justify replacing the incumbent?

**Incumbent.** `V0_champion` is byte-identical to the recovered 0.20 zip: `agent.yaml` (324 B), `configs/sampling.yaml` (119 B), `eval_config.yaml` (94 B), and `prompts/system.md` (4,246 B) all match the Kaggle submission `57918661` extraction exactly. The prompt is stored at [prompts/champion_020.md](./prompts/champion_020.md).

**Subset.** Random sample within each repository with seed `20261112`, default 4 tasks per repo. The sampler auto-expands to at least 12 tasks because HTTPX contributes only one dev task; the actual subset was 13. Every variant saw the same subset.

**Variants.** `V0_champion` (exact 0.20 config), `V1_nothink` (`include_thoughts: false`), `V2_budget` (action-biased prompt, edit by call 12, 36 calls / 100 turns), `V3_nograph` (champion minus the 3 graph tools), `V4_combo` (`V1` + `V2`).

**Result.** The run completed cleanly in 19,128 s (~5.3 h) and the gate failed by design: no candidate reached +3 tasks. The notebook wrote `submission_gate_failed.zip` (2,909 B) instead of `submission.zip`, so nothing was submitted.

| Variant | Resolved | Empty patches | Mean calls | Mean duration | Gate margin |
|---|---|---|---|---|---|
| `V0_champion` | 5/13 | 3 | 22.9 | 277.1 s | control |
| `V1_nothink` | 5/13 | 4 | 20.5 | 276.1 s | +0, empty +1 |
| `V2_budget` | 5/13 | 3 | 27.5 | 306.3 s | +0, 1.11x slower |
| `V3_nograph` | 4/13 | 3 | 23.2 | 273.1 s | -1 |
| `V4_combo` | 4/13 | 5 | 23.1 | 303.9 s | -1, empty +2 |

### Run 6 post-mortem (2026-11-12)

**Nothing malfunctioned.** The missing `submission.zip` is the gate working: a candidate had to beat the champion by at least 3 tasks, add no empty patches, and stay within 1.20x of the champion's mean duration. No candidate cleared it, so the notebook deliberately packaged the champion only as `submission_gate_failed.zip`. Submitting a tied or regressed variant would have risked another 0.12-style result.

**All five variants failed the same 8 tasks:** `fastapi_14266`, `fastapi_15588`, `httpx_3672`, `requests_6629`, `requests_7315`, `requests_7328`, `rich_3296`, `rich_3521`. The 13-task subset is also easier than the hidden set (champion 5/13 = 38.5% vs the official 0.20), and one of the five wins is not real: `fastapi_14851` passes at baseline with an empty patch for `V0`/`V1`/`V2`/`V4`; `V3` lost it only because it never called `submit_patch` after the budget gate blocked its edit.

**The binding constraints are visible in the traces:**
- `fastapi_14266` hit the **30-call cap at 217 s**, not the time cap. The agent found `get_openapi` at call 31 and its `edit_file` was rejected with `BudgetExceeded`, then `submit_patch` returned `patch_size: 0`. A 45-call budget is the direct lever.
- `rich_3521` hit the **480 s wall after 13 steps without editing**; it was still probing `Segment.split_cells` edge cases. `requests_7328` also hit 480 s while debugging its own reproduction.
- `httpx_3672` returned **`test_exit_code=2`** (collection/syntax error), not an assertion failure. The agent submitted a multi-file patch without an import or compile check; one broken edit is enough to score 0.
- `requests_6629` passed the agent's own pickle test but the hidden test failed. The agent added `__reduce__` delegating to `CompatJSONDecodeError.__reduce__`, which unpickles to the **stdlib** `JSONDecodeError`, not `requests.exceptions.JSONDecodeError`. Its self-test printed values but never asserted the type.
- `fastapi_15588` rejects only `\n` in `event`/`id`; the issue says "multi-line content", which also includes `\r` and `\r\n`.
- `requests_7315` and `rich_3296` produced plausible minimal patches that still failed the hidden test; without the published `test_patch` it is not possible to tell whether the agent edited the wrong layer or missed an edge case. Run 7 adds a diagnostic that prints the test and gold patches for failed tasks.
- **Prompt bug:** the champion prompt says to put scratch files in `/tmp`, but `write_file('/tmp/repro.py')` fails with `Path traversal detected`. The agent must use `run_command` with a heredoc for `/tmp`; `write_file` only works inside `/workspace`. This wasted calls in `requests_7315` and `rich_3296`.

## Run 7 - budget + repair prompt (executed 2026-11-13, gate failed by design)

**Question.** Can a larger per-task budget and a repair prompt that targets the Run 6 failure modes beat the exact champion by at least 3 tasks on the same 13-task subset?

**Variants.**

| Variant | Lever under test | Budget |
|---|---|---|
| `V0_champion` | Exact 0.20 config (control) | 30 calls / 80 turns / 8 min |
| `V5_repair` | Repair prompt + larger budget | 45 / 100 / 15 |
| `V7_budget` | Champion prompt retimed for a larger budget | 45 / 100 / 15 |

Run order is `V0`, `V5`, `V7` so a slow run still measures the most promising candidate first. `V7` isolates the budget: same prompt content, only the budget numbers and phase call ranges change. `V5` adds the repair rules. Comparing `V7` to `V0` says whether time/calls alone are enough; comparing `V5` to `V7` isolates the prompt.

**Outcome (2026-11-13, kernel v10, COMPLETE).**

| Variant | Resolved | Δ vs champion | Failed | Wall | Errors |
|---|---|---|---|---|---|
| `V0_champion` | **5/13** | — | 8 | 48 min | 0 |
| `V5_repair` | **6/13** | +1 | 7 | 40 min | 0 |
| `V7_budget` | 4/13 | −1 | 9 | 78 min | 0 |

- **The budget was the wrong lever.** `V7_budget` lost 2 tasks vs the champion and was 1.6x slower. It is now dropped from the default run (it stays measurable as a knob, not as a default candidate).
- **`V5_repair` was the best candidate but reached only +1**, against a +3 gate. The notebook wrote `submission_gate_failed.zip` (2,909 bytes, byte-identical to the 0.20 champion) and submitted nothing.
- **The +3 gate was mathematically unreachable this round**: the best achievable margin was +2 (the 3 champion failures `fastapi_14266`, `requests_6629`, `requests_7328` have no reachable fix), so `max_pass = 11` while `required = 13`. The notebook recorded that and still required +3. That is a harness defect, not a result.
- **All 8 champion failures are now accounted for**: 3 unscoreable in this environment (missing test dependency `inline_snapshot` in `fastapi_14266`; `recursive dependency involving fixture 'httpbin'` in `requests_6629` + `requests_7328`), 2 self-inflicted regressions in the champion prompt itself (`rich_3296`, `httpx_3672`), 1 message-wording test (`fastapi_15588`), 1 wrong-direction change (`requests_7315`), and 1 solved by `V5_repair` (`rich_3521`).

**Repair prompt changes.** (1) `submit_patch` and `get_status` are free; call `submit_patch` even on an unchanged tree. (2) `write_file` cannot write to `/tmp`; use a `run_command` heredoc. (3) After the last edit, run `python -c "import <package>"` or `python -m compileall` before submitting. (4) Self-tests must assert the exact type, message, and fields; serialization must assert `type(loaded) is type(original)`; newline checks must cover `\n`, `\r`, and `\r\n`. (5) Enumerate every bullet/field in the issue and verify each against `git diff`. (6) For bare-title issues, inspect the function's existing tests and try boundary cases. (7) Never end with an empty patch while calls remain.

**Gate (as executed, superseded).** Same +3 resolved margin and no empty-patch increase. The slowdown cap was **1.875x** instead of 1.20x: the candidates were allowed 15 minutes instead of 8 (15/8 = 1.875), so a 1.20x cap would disqualify the budget lever by construction. Nothing cleared the margin, so the notebook wrote `submission_gate_failed.zip`. The +3 requirement is now replaced by the headroom-aware margin and zero-regression rule described under Run 8.

**Diagnostics.** The notebook now captures verification output when the evaluator exposes it, and a new cell prints the published `test_patch` and (if exposed) the gold `patch` for tasks failed by the promoted variant and the champion. This is dev-set analysis only; the agent never sees these patches.

**Runtime.** 3 variants x 13 tasks. Worst case is ~8.2 h at the 15-minute cap; the notebook stops at 660 minutes, leaving margin under Kaggle's 12-hour limit. A truncated run cannot pass the gate.

**Expected metric vs outcome.** The plan called for at least +3 tasks, with the budget expected to convert `fastapi_14266` (call cap), `rich_3521` (time wall) and possibly `requests_7328` (time wall), and the repair prompt expected to convert `httpx_3672` (import check), `requests_6629` (type assertion) and `fastapi_15588` (CR/LF coverage). Actual: the budget converted **none** of its three and broke two (`rich_3296`, `httpx_3672`); the repair prompt converted exactly one (`rich_3521`) and additionally recovered the champion's own `httpx_3672`/`rich_3296` regressions, which is why it measured 6/13 rather than 5/13. Three of the six "needed wins" are unscoreable in this environment, so the real reachable target was +2, not +3.

**Post-run decision.** Nothing cleared the gate, so nothing was promoted and the 0.20 champion stands. `V7_budget` is dropped from the default run on measured evidence (4/13, strictly worse and slower). `V5_repair` is kept as a measured control: it proved the repair rules help, and Run 8 adds rules 7-10 on top of them. No submission was made; 1 submission slot remained for the day.

**Push.** Kernel version 10 pushed 2026-11-12 and executed 2026-11-13 (COMPLETE). Post-run analysis: `python scripts/analyze_run7.py <output_dir>` prints the gate table, trace metrics, and failed-task tails, and extracts the notebook's failed-task diagnostics. Notebook: https://www.kaggle.com/code/basselashraf/gemma-4-developer-agent (public since the paper track ended; superseded by the private Run 8 notebook below).

### Run 7 next actions (done)
1. ~~Confirm version 10 starts and prints the 13-task subset plus all three variant directories.~~ Done.
2. ~~Monitor through `V0_champion`, `V5_repair`, `V7_budget`.~~ Done: 5/13, 6/13, 4/13.
3. ~~Read `results/matrix.csv` and the gate table.~~ Done: gate failed at +1, `submission_gate_failed.zip` written, nothing submitted.
4. Diagnostics extracted and triaged: all 8 champion failures classified (3 unscoreable, 2 self-inflicted, 1 wording, 1 direction, 1 solved by V5). Feeds Run 8.

## Run 8 - headroom-aware gate + rules 7-10 candidate (built, pending Kaggle run)

**Question.** With the +3 gate unreachable and the budget lever disproven, can a repair candidate that targets the two self-inflicted regressions and the two reachable wording/direction failures beat the exact champion by a *reachable* margin, under a gate that no longer hides regressions?

**Harness fixes** (all in `scripts/build_notebook.py`; notebook kernel version 2 of `basselashraf/gemma-4-developer-agent-2`):

1. **Headroom-aware promotion margin.** `required = max(1, min(MIN_MARGIN, max_pass))`, where `max_pass` comes from the measured champion headroom with unscoreable tasks excluded. A task nobody can pass can no longer make the gate unwinnable; +1 becomes promotable only when +1 *is* the ceiling.
2. **Zero-regression rule.** Passing also requires the champion's resolved set to be a subset of the candidate's (`regressed == 0`). A candidate that wins 2 and loses 2 can no longer pass on net margin alone.
3. **Unscoreable tasks are not agent failures.** `is_unscoreable_task` detects the missing-dependency and fixture-recursion signatures (and any task failing identically in every variant) and reports them separately, so the score reflects the patchable set.
4. **`submission.zip` is always written.** On a pass it holds the promoted candidate; on a fail it holds the unchanged 0.20 champion with a banner stating it reproduces 0.20. The file is no longer produced only when the gate passes.

**Variants.**

| Variant | Lever under test | Budget |
|---|---|---|
| `V0_champion` | Exact 0.20 config (control) | 30 / 80 / 8 |
| `V6_repair2` | `V5` rules 1-6 **+ rules 7-10** (targeted at the reachable failures) | 45 / 100 / 15 |
| `V5_repair` | Run 7's measured best, kept as control | 45 / 100 / 15 |

Run order is `V0`, `V6`, `V5`, so the new candidate is measured first. `V7_budget` is dropped (measured 4/13, strictly worse and slower). Rules 7-10 added on top of `V5`: (7) never submit an empty patch while calls remain; (8) reproduce the issue's exact failure message before editing and assert it character-for-character (watch CR/LF and trailing whitespace); (9) inspect the function's existing tests and probe boundary values for bare-title issues, and for wrong-direction failures re-read the issue statement and confirm the direction of the change against the expected value; (10) after the last edit run `python -m compileall` and the relevant import check before submitting.

**Expected metric.** Reachable ceiling is +2 (`fastapi_15588`, `requests_7315`) once the 3 unscoreable tasks are excluded; the 2 self-inflicted regressions are recovered by construction because `V6` builds on `V5`. Target: `V6_repair2` >= 7/13 resolved with 0 regressions vs `V0`, which under the new gate is a pass. Decision rule: promote `V6_repair2` if it passes; else promote `V5_repair` only if *it* passes the new gate; else submit nothing and keep the champion.

**Runtime.** 3 variants x 13 tasks, worst case 585 min at the 15-minute cap, under the 660-minute notebook stop and Kaggle's 12-hour limit.

**Validation.** `python scripts/simulate_gate.py` executes the real generated notebook cells against the Run 7 result matrix: 29 checks across three scenarios (`replay`, `no_gain`, `one_variant_env`), covering pass-with-promotion, fail-by-margin, the always-write packaging rules, the unscoreable classification (including that an env signature in a *single* variant does **not** exclude a task), and `validate_submission.py` acceptance of both produced zips. It must stay green after any generator change.

**Pre-run fixes (2026-11-13, before starting Run 8).**
1. **Unscoreable rule now enforces its own invariant.** The comment required the env signature to be identical across all variants, but the code flagged a task if *any* variant showed it — so one variant's patch-caused `ModuleNotFoundError` would drop the task from the denominator for every variant and could hide a real regression. It now requires: >= 2 variants, every variant showing an env signature, and every variant unresolved. Verified by the new `one_variant_env` simulation scenario.
2. **Stale notebook markdown fixed.** Section 3 still described `V7_budget` as an active variant and section 2 claimed a 16-task default subset; both now match the run (`V6_repair2` / `V5_repair`, 13-task subset).

**Push.** Kernel `basselashraf/gemma-4-developer-agent-2` (private), **version 4**, pushed 2026-11-13 with `--no-run` (saved, not running). Versions 2 and 3 are superseded (3 was pushed with a stale copy and never run). The pulled v4 copy was compared cell-by-cell against the local notebook: 18/18 cell sources identical, both fixes present — Kaggle only minifies the JSON on save, so raw file hashes differ while content does not. Notebook: https://www.kaggle.com/code/basselashraf/gemma-4-developer-agent-2. The root-level `kernel-metadata.json` (which targeted the legacy kernel) was renamed to `kernel-metadata.json.legacy`, so `kaggle kernels push` from the repo root now fails with `Metadata file not found` instead of creating another version of the old notebook; pushes run from `notebook2/` only. `AGENTS.md` and `HARNESS_README.md` both name the new notebook as the notebook of record.

### Run 8 next actions
1. Start version 4 of `gemma-4-developer-agent-2` and confirm it prints the 13-task subset, the headroom-aware `required` value, and all three variant directories.
2. Monitor `V0_champion` -> `V6_repair2` -> `V5_repair`; expected wall time ~2.5-9.75 h.
3. Read the gate block and `results/matrix.csv`. `submission.zip` will exist either way: submit it only if the gate block says `PASSED`; otherwise the file reproduces 0.20 and must not be submitted.
4. If `V6_repair2` fails, use its failed-task output to write rules 11+ for Run 9.

## Run 10 - Clean 6-Tool + 40-Call Decoupled Budget + Lean Prompt (`V10_clean40` vs `V0_champion`)

**Question.** Can stripping the 3 graph tools (eliminating Section 6 prompt injection and schema bloat), decoupling budget to 40 calls / 7 minutes / 120s timeout, and using a lean 2,420-char early-edit prompt (`V10_clean40`) beat the 0.20 champion on an interleaved paired A/B evaluation across ~30 scoreable tasks?

**Context & Calibration.**
- Submitting `V0_champion` across three separate runs produced **0.20** (Run 1, ~12/58 public LB tasks), **0.13** (Sub 58343141, ~7-8/58 tasks), and **0.17** (Sub 58403895, ~10/58 tasks). The empirical mean of the champion is **~0.168** with a binomial $\sigma \approx 2.9$ tasks on the ~58-task public test split.
- Prompt checklists (V8) bloated prompt length to 6,248 chars and caused 8-minute timeouts (`rich_3521`). Extended thinking (V9) slowed turn latency to 45-60s.
- Run 10 pivots from defensive checklists to harness physics optimization: lower turn latency, delayed context compaction, earlier edits, and call budget headroom.

**Variants.**

| Variant | Registry | Budget | Prompt | Lever under test |
|---|---|---|---|---|
| `V0_champion` | 9 tools (incumbent) | 30 calls / 8 min / 240s | 4,246 ch | Exact 0.20 reference control |
| `V10_clean40` | 6 tools (clean) | 40 calls / 7 min / 120s | 2,420 ch | No graph tools + 40 calls / 7 min + lean early-edit prompt |

**Design & Gate.**
- Interleaved task outer-loop: 13-task base subset first, then shuffled dev tasks.
- Paired McNemar sign-test and net-win gate: `net_wins >= 3`, `p_value <= 0.10`, `empty_delta <= 0`, `slowdown <= 1.25x`.
- With only 2 variants, ~30 tasks complete in ~3.5-4.5 hours (well under the 640-minute stop and Kaggle's 12-hour limit).
- Offline gate simulation: `python scripts/simulate_gate.py` (ALL CHECKS PASSED across pass_promo, no_gain, and env filtering).
- Pushed to Kaggle: `basselashraf/gemma-4-developer-agent-2` **version 7** (`--no-run`).

### Run 10 post-mortem (2026-11-18, sub 58527314, scored 0.13)
- **Execution**: Run completed in 37,440 s (~10.4 hours) across 61 tasks per variant (122 task runs).
- **Outcome**: `V0_champion` resolved 18/61 (29.5%), `V10_clean40` resolved 17/61 (27.9%). V10 won 1 (`fastapi_15589`), V0 won 2 (`fastapi_14419`, `rich_3521`), 16 both passed, 42 both failed. Net wins: -1.
- **Gate**: Failed by design (`net_wins < 3`). The notebook fell back to packaging `V0_champion` into `submission.zip`. The user submitted this fallback, producing the 4th score for the champion on the public leaderboard (0.13).
- **Root-cause classification of the 42 mutual failures**:
  1. *Environment unscoreable*: 19/42 tasks (45%) fail due to missing dependencies (`inline_snapshot`, `dirty_equals`, `httpbin` fixture recursion).
  2. *Wall-clock timeouts*: 5/42 tasks exhausted 7-8 min in only 6-15 turns due to INT4 turn latency.
  3. *Exact assertion/regex mismatches*: 6/42 tasks (e.g. `fastapi_15588` wrote wrong error string).
  4. *Subtle logic/export regressions*: 12/42 tasks (e.g. `httpx_3672` broke `Stream` export, `rich_3296` returned `ipython`).
- **Comprehensive Brief**: See [RUN10_POST_MORTEM_AND_PLANNING_BRIEF.md](./RUN10_POST_MORTEM_AND_PLANNING_BRIEF.md) for the complete analysis and prompt/harness specifications prepared for frontier model planning.

## Run 11 - Frontier Architecture + include_thoughts: false + Curated Scorable Benchmark (`V11_frontier` vs `V0_champion`)

**Question.** Can stripping thoughts from message history (`include_thoughts: false`), removing the 3 graph tools (clean 6-tool registry), applying the frontier-designed verification prompt (`FRONTIER_PROMPT`), and running on a curated 16-task scorable benchmark beat the 0.20 champion in ~2.0-2.5 hours?

**Key Architectural Levers:**
1. **`include_thoughts: false`**: Per-turn reasoning remains fully active during tool call generation, but `<thought>` tokens are excluded from subsequent turns' message history. Eliminates the KV cache ballooning that caused 6-turn timeouts in Run 10.
2. **Clean 6-Tool Minimal Registry**: Zero graph tool schemas, no Section 6 prompt injection, saving ~400 tokens per turn.
3. **Frontier Verification Prompt (`FRONTIER_PROMPT`, ~1,840 chars)**:
   - Mandatory public symbol import checks (`from pkg import Symbol`) to catch collection/packaging errors (`httpx_3672`).
   - Verbatim exception error message assertions to catch regex mismatches (`fastapi_15588`).
   - Clean source-only rule banning `/workspace` scratch files and avoiding `/tmp` traversal traps.
4. **Curated Scorable Benchmark (16 tasks)**: The 19 known environment-broken tasks (missing `inline_snapshot`, `dirty_equals`, `httpbin` fixture loops) are excluded upfront. Evaluates in ~2.0 to 2.5 hours instead of 10.4 hours.

**Variants.**

| Variant | Registry | Budget | Thoughts in History | Prompt | Lever under test |
|---|---|---|---|---|---|
| `V0_champion` | 9 tools (incumbent) | 30 calls / 8 min / 240s | true | 4,246 ch | Exact 0.20 reference control |
| `V11_frontier` | 6 tools (clean) | 40 calls / 8 min / 120s | false | 1,840 ch | Frontier prompt + include_thoughts: false + clean 6 tools |

**Design & Gate.**
- Interleaved task outer-loop: 12-task base scorable subset first, then 4 more scorable tasks from seeded shuffled order (16 total).
- Paired McNemar sign-test and net-win gate: `net_wins >= 2`, `p_value <= 0.10`, `empty_delta <= 0`, `slowdown <= 1.25x`.
- Max runtime: capped at 200 minutes (~3.3 hours).
- Offline gate simulation: `python scripts/simulate_gate.py` (ALL 13 CHECKS PASSED across `pass_promo`, `no_gain`, and `single_variant_env`).
- Pushed to Kaggle: `basselashraf/gemma-4-developer-agent-2` **version 9** (`--no-run`).

### Run 11 next actions
1. Start Version 9 of `basselashraf/gemma-4-developer-agent-2` on Kaggle (GPU: 4x L4).
2. Monitor interleaved progress: `V0_champion` vs `V11_frontier` across the 16 scorable tasks (expected runtime: ~2.0-2.5 hours).
3. If the gate reports `GATE PASSED`, download and submit `submission.zip` to the competition. If it reports `GATE FAILED`, do not submit.

## Run 11 post-mortem (2026-11-24)

**Question.** Can `V11_frontier` (clean 6-tool registry, `include_thoughts: false`, 2,272-char `FRONTIER_PROMPT`) beat the 0.20 champion (`V0_champion`) by net ≥ +2 on the 16-task curated benchmark (≤12 tasks needed)?

**Outcome:** Gate failed by design. `Gate passed: False | no candidate cleared the statistical gate (see blocked_by above)`. `submission.zip` holds the unchanged `V0_champion` (2,909 B).

**Gate numbers (recomputed from `scratch/kernel_out_run11/results/matrix.csv`; the notebook's `display(gate)` table is not in the log).**
- Scorable: 14/16 — `fastapi_14361` (missing `inline_snapshot`) and `requests_7505` (fixture recursion) excluded.
- `V0_champion`: 6 resolved — fastapi_14077, fastapi_9425, requests_6644, rich_3882, rich_4077, rich_3521.
- `V11_frontier`: 5 resolved — same set minus `rich_3521`.
- Wins: 0; Losses: 1 (`rich_3521`); **net = −1** (< +2) → gate blocked.
- **p = 1.000** (> 0.10): only 1 discordant task and it went to the champion.
- **empty_delta = +2** (V11: `rich_3521` [timeout, 0 patch], `fastapi_15280` [exit 1, 0 patch], `rich_3064` [exit 1, 0 patch]; champion: `fastapi_15280` [exit 1, 0 patch]).
- Slowdown: 0.89 — fine.
- Common mutual failures (8): fastapi_14609, fastapi_15280, httpx_3672, requests_7309, requests_7315, rich_3064, rich_3296, rich_4070 — no wins available there either.

**Why `V11_frontier` lost (root causes).**
1. `rich_3521` — the single champion win. V11_frontier **timed out at the 8-min cap** (`t=480.9s`, exit −1, patch 0, "Agent exceeded session timeout (8 min)" in `scratch/kernel_out_run11/gemma-4-developer-agent-2.log`). From `scratch/kernel_out_run11/results/V11_frontier/traces/trace_rich_3521.json`: the agent spent the run probing `Segment.split_cells` with repeated `run_command` one-liners, received a continuation nudge at t≈472s, and never edited or submitted — the classic `rich_3521` wall seen in Run 6. V0_champion solved it (440-char patch, 415.7s, 20 calls).
2. Empty-patch fails beyond the champion's: `fastapi_15280` hit the 40-call budget (exit 1, 0 patch, 40 calls — tool-budget exhaustion), `rich_3064` produced a 0-char patch (32 calls, 165s).
3. Mutual failures (see above) were shared; `V11_frontier` lost nothing to the champion there.

**Diagnostics & tools.** `scratch/analyze_run11.py` (summary + per-task matrix + env reasons), `scratch/inspect_run11_details.py`, `scratch/inspect_run11_traces.py`, `scratch/kernel_out_run11/gemma-4-developer-agent-2.log` (145937 B JSONL), `scratch/run11_log_summary.txt`, `scratch/run11_analyze_out.txt`, `scratch/run11_traces_out.txt`.

**Next actions (Run 12).**
- Rule candidate: edit early on `rich_3521`-type probes (edit by call ~12 per the repair prompt convention); ensure submit_patch is emitted before the 40-call budget.
- Re-evaluate on the 16-task benchmark; target V11 ≥ +2 vs champion with the new gate.

## Run 12 post-mortem (2026-11-29)

**Question.** Can `V12_fast1024` (6 clean tools, `thinking_budget: 1024`, `include_thoughts: true`, 40 calls / 8 min / 90s timeout, `{problem_description}` + `{hints?}` pinned at bottom) beat `V0_champion` on a 32-task benchmark (`MIN_NET_WINS = 3`, `GATE_ALPHA = 0.15`, `MAX_SLOWDOWN = 1.25x`)?

**Outcome:** Gate failed by design (`Gate passed: False | no candidate cleared the statistical gate (see blocked_by above)`). `submission.zip` (2,909 B) fell back to `V0_champion`.

**Gate numbers (from `scratch/kernel_out_latest/results/matrix.csv`).**
- Scorable: 27/32 — 5 auto-excluded as unscoreable (`fastapi_13786`, `fastapi_14371` [`dirty_equals`], `fastapi_14964` [`inline_snapshot`], `requests_6592`, `requests_7502` [`httpbin` fixture recursion]).
- `V0_champion`: **11/27** (40.7%), 1 failed empty patch (`rich_3938`), mean 21.9 calls, mean 243.6 s.
- `V12_fast1024`: **13/27** (48.1%), 2 failed empty patches (`fastapi_15661`, `fastapi_15800`), mean 30.9 calls, mean 291.5 s.
- Wins (4): `fastapi_14419`, `fastapi_14616`, `rich_3777`, `rich_4077`. Losses (2): `rich_3521`, `rich_3882`. Both pass: 9. Both fail: 12.
- Blocked by: `net +2 < +3`, `p = 0.344 > 0.15`, `failed empty patches +1` (`slowdown = 1.20x <= 1.25x` passed).

**Root causes of the 2 losses & 2 empty patches.**
1. `rich_3882` (loss) & `fastapi_15800` (empty patch): exhausted all 40 calls before the first real `edit_file`, hitting `BudgetExceeded (40 calls)` at step 42/43. On `rich_3882`, `V12` wrote `repro.py` and `repro_markup.py` via `write_file` and submitted a 1,511-byte patch containing only those two untracked scratch files.
2. `fastapi_15661` (empty patch): ran `grep -r "release" . | grep "scripts"` 8 consecutive times and timed out at 487.3 s with 0 edits.
3. `rich_3521` (loss): created 4 `repro*.py` files via `write_file` and submitted a 1,092-char patch that failed 4 `test_split_cells_mixed` tests.

## Run 13 - hardened `V13_fast1024` (pushed and running)

**Question.** Keeping the Run 12 architecture that reached 13/27 (`thinking_budget: 1024`, `include_thoughts: true`, 6 clean tools, 40 calls / 8 min / 90s timeout), do (1) banning `write_file` for repro/test scripts, (2) forbidding repeated identical `run_command`/`read_file` calls plus enforcing a call-16 first-edit deadline (never passing call 25 unedited), and (3) excluding the 5 newly identified unscoreable tasks clear the statistical gate (`net >= +3`, `p <= 0.15`, `empty_delta <= 0`, `slowdown <= 1.25x`) on 32 scorable tasks?

**Expected metric.** Eliminate the `rich_3882` / `fastapi_15800` / `fastapi_15661` empty/late-edit regressions while retaining Run 12's +4 wins, targeting `>= 15/32` resolved (`net >= +3`, `p <= 0.15`, `empty_delta <= 0`).

**Next actions (Run 13).**
1. Wait for `basselashraf/gemma-4-developer-agent-2` Run 13 to finish on Kaggle (~5–6 h).
2. Download outputs via `kaggle kernels output basselashraf/gemma-4-developer-agent-2 -p scratch/kernel_out_run13` and inspect `Gate passed` and `results/matrix.csv`.
3. Submit `submission.zip` ONLY if `GATE PASSED`; otherwise diagnose remaining failures.

## Methodological Evolution & Empirical Insights

### Why PRISM-v1 Regressed (0.20 -> 0.17):
1. **Graph-First Token Bloat**: Precomputed graph tools (`search_similar_code`, `get_code_neighbors`) returned broad AST dictionaries without line numbers, burning 2–4 calls and saturating the 32k context window.
2. **Synthetic Reproduction Script Trap**: Requiring `/tmp/repro.py` before editing caused quantized Gemma 4 31B to write flawed setup/mock scripts, causing the agent to waste turns debugging its own test rather than fixing the code.
3. **Token Truncation**: Setting `max_output_tokens: 8192` with `thinking_budget: 4096` left only ~4k tokens for tool emission, truncating `<|tool_call|>` on larger edits.
4. **Edit Match Rejection**: The rigid Two-Anchor rule caused `FileEditError` on nested indentation without an execution fallback.

### PRISM-v2 Fixes:
1. **Fast Bounded Grep**: Direct `git grep -n -F` and `git ls-files` without graph noise.
2. **In-Situ Verification**: Zero scratch files; directly runs `timeout 60 python3 -m pytest tests/path -k <symbol> -x -q`.
3. **16,384 Output Tokens**: Full headroom for thoughts + tool calls.
4. **Resilient Python Fallback**: If `edit_file` fails twice, executes an inline Python script with exact count assertion.

## Important constraints

- Treat `agent.yaml` as the contract: the harness compiles declarative configuration and does not execute arbitrary competitor Python entrypoints.
- Stay within the supported model registry and the per-task time/tool/turn budgets.
- The final score is hidden-set resolution rate, so optimize reliable patches rather than a single showcase task.

## Sources

- [Official competition overview](https://www.kaggle.com/competitions/gemma-4-developer-agent/overview)
- [Kaggle data/file listing](https://www.kaggle.com/competitions/gemma-4-developer-agent/data)
- Local Kaggle artifact: [HARNESS_README.md](./HARNESS_README.md)
- Related paper track: [hackathon-paper/progress.md](./hackathon-paper/progress.md)
