# Gemma 4 Developer Agent: Execution Plan

Work through the phases in order. Each phase ends with an exit check, so you know when to move on. Facts about the harness come from `HARNESS_README.md`. Anything marked **(verify)** is something that could not be confirmed from the documents.

**Fixed deadlines (23:59 UTC):**

- Entry and team merger: **Nov 25, 2026** (you must accept the rules before this date)
- Final submission: **Dec 2, 2026**

---

## Key facts to keep in mind

- **Context window is 32,768 tokens.** Keeping the agent's context small is the core design problem.
- **Tool limits:** `read_file` returns at most 150 lines / 10,000 characters per call. Command output is cut at 5,000 characters. Every tool call except `submit_patch` and `get_status` counts against the tool-call budget.
- **Time:** the total limit is 12 hours for about 120 hidden tasks. The scorer defaults (60 min, 100 tool calls per task) are too generous, so set your own limits in `eval_config.yaml`.
- **One base model per submission.** Allowed: `gemma-4-31b-it-qat-w4a16-ct`, `gemma-4-12b-it-qat-w4a16-ct`, `gemma-4-e4b-it-qat-w4a16-ct`, `gemma-4-e2b-it-qat-w4a16-ct`. E2B/E4B submissions are also eligible for the $10,000 small-model bonus.
- **Submission is declarative only:** YAML, prompts, skills, and optional LoRA adapters. No custom Python tools (skill scripts run in the sandbox via `run_skill_script`).
- **Allowed file extensions:** `.yaml`, `.yml`, `.md`, `.txt`, `.py` (skill scripts), `.json` (adapter config), `.safetensors`. Total unpacked size must be under 3 GiB.
- **Patch gotchas:**
  - Edits to test files and to `conftest.py`, `pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg` are stripped and discarded.
  - Untracked scratch files in `/workspace` end up in the patch, so use `/tmp` for repro scripts.
  - If the agent never calls `submit_patch`, the harness still extracts and verifies the working-tree diff.
- **Truncation risk:** a long thought followed by a big `edit_file` can hit `max_output_tokens` and cut the tool call. Use small, incremental edits.

---

## Phase 0: Setup and orientation

- [ ] Accept the competition rules on Kaggle.
- [ ] Check your weekly GPU quota on your Kaggle profile. L4x4 sessions use quota at twice the rate of T4x2/P100.
- [ ] Read the competition **Code** and **Discussion** tabs. Look for an official starter notebook and any posts about Docker/sandbox setup in notebooks.
- [ ] Open the dataset and note what it contains: `tasks.jsonl`, `snapshots/`, `graphs/`, `embeddings/`, `wheels/`, `HARNESS_README.md`, and `sample_submission/` **(verify)**.
- [ ] Reread sections 4-8 of the README (evaluation lifecycle, tools, budgets, patch extraction and verification).

**Exit check:** you know your quota, you have found a starter notebook (or know there is none), and you understand the submission format.

---

## Phase 1: Prove the pipeline works

Goal: get a valid score on the leaderboard with minimal changes.

- [ ] Fork the starter notebook, or build one that installs `swegemma` / `adk-submission` offline from the dataset **(verify how)**.
- [ ] Attach the competition dataset. Enable the L4x4 accelerator with internet off.
- [ ] Run `swegemma eval` on 2-3 dev tasks with `--sandbox subprocess` first, since Docker may not be available in notebooks **(verify)**.
- [ ] Write results to `/kaggle/working/results/...`.
- [ ] Download `summary.json` and one trace to confirm the outputs look sane.
- [ ] Zip the sample submission and submit it unchanged to confirm packaging is valid.

Example command shape (adapt paths to the notebook):

```bash
swegemma eval \
  --tasks tasks.jsonl \
  --snapshots-dir snapshots \
  --submission-dir sample_submission \
  --results-dir /kaggle/working/results/run_01 \
  --sandbox subprocess \
  --task-ids <id1> <id2> \
  --concurrency 1
```

**Exit check:** you have a leaderboard score and a notebook that runs end to end. This score is your baseline.

---

## Phase 2: Build a workflow that does not waste GPU time

Goal: iterate without spending GPU quota on config errors.

- [ ] Create a working folder on your own machine (or a CPU-only notebook) with:

  ```text
  submission/
  ├── agent.yaml
  ├── eval_config.yaml
  ├── prompts/
  │   ├── system.md
  │   └── analyzer.md
  └── sub_agents/
      └── code_analyzer.yaml
  ```

- [ ] Write a small CPU-only validation script that checks:
  - exactly one root config file
  - one model name across all agents and subagents
  - only allowed file extensions
  - no symlinks and no `..` paths
  - total size under 3 GiB
- [ ] Define a fixed **dev subset** of 15-20 tasks spread across FastAPI, Requests, Rich, and HTTPX. Save the task IDs in a file.
- [ ] Make a notebook that takes your submission zip as input, runs the subset, and saves `results/`, `traces/`, and `logs/` to `/kaggle/working`.
- [ ] Reference the dataset directly at `/kaggle/input/...` instead of copying it.

**Exit check:** you can edit config offline, upload it, and run the subset with one click.

---

## Phase 3: First custom agent (small model)

Start with **E4B** (`gemma-4-e4b-it-qat-w4a16-ct`). It is faster, cheaper per run, and eligible for the small-model bonus.

### System prompt workflow

- [ ] Locate first: use `search_similar_code`, `get_code_neighbors`, and `get_code_subgraph` before reading files.
- [ ] Put repro scripts in `/tmp`, never in `/workspace`.
- [ ] Make small, incremental edits.
- [ ] Run only the relevant tests.
- [ ] Never edit tests, `conftest.py`, `pytest.ini`, or `pyproject.toml`.
- [ ] Clean up any scratch files in `/workspace`, then call `submit_patch()` as the final action.
- [ ] Check `get_status` occasionally (it is free).

### Generation config (per the README)

- [ ] `thinking_config.thinking_budget: 4096` and `include_thoughts: true`
- [ ] `max_output_tokens: 16384`
- [ ] Omit `thinking_level` when serving through vLLM with adapters.

### `eval_config.yaml`

- [ ] Choose conservative per-task limits. Total time is 12 hours for about 120 hidden tasks, so do not rely on the 60-minute default.

```yaml
evaluation:
  timeout_seconds: 300
  max_tool_calls: 50
  max_time_minutes: 10
  max_turns: 100
```

(Illustrative values only. Tune them from your own measurements.)

**Exit check:** you have a pass rate and an average time per task for E4B on the dev subset.

---

## Phase 4: Failure analysis loop

Repeat, changing **one thing per run**:

1. Run the dev subset.
2. Download `traces/` and `logs/` and read the failures offline (no GPU cost).
3. Tag each failure: wrong file, bad edit, truncated tool call, out of budget, test misread, patch conflict, scratch file in patch.
4. Fix the most common category in the prompt, config, or subagent.
5. Record the change and the new pass rate in a log.

Levers to try, roughly cheapest first:

- [ ] Prompt wording and workflow order
- [ ] Thinking budget and token limits
- [ ] Per-task time and tool-call limits
- [ ] Read-only analyzer subagent (`agent_tool` with `skip_summarization: true`) to keep file reads out of the main context
- [ ] A skill (`SKILL.md`) with repo-specific conventions for the four repos
- [ ] Sampling parameters (temperature, seed)

**Exit check:** improvements level off, or the top failure category is something prompts cannot fix.

---

## Phase 5: Model comparison

- [ ] Run the best config on the same subset with E2B, 12B, and 31B. Only the model name changes.
- [ ] Note that 12B uses a model-specific vLLM flag in the harness **(verify it works in your notebook)**.
- [ ] Record pass rate and time per task for each model.
- [ ] Choose by pass rate **under the time budget**, not pass rate alone. A slower, stronger model can lose if it runs out of the 12 hours.
- [ ] Decide whether to target the small-model bonus (E2B/E4B) or the main track with a larger model.

**Exit check:** one model chosen, with numbers to justify it.

---

## Phase 6: Hardening before final submission

- [ ] Run a larger sample (or the full dev set if quota allows) to confirm the subset results hold up.
- [ ] Check the budget math: number of tasks x average time per task must fit comfortably in 12 hours, with a margin.
- [ ] Confirm no patches contain scratch files or test edits.
- [ ] Confirm every `agent.yaml` and subagent file declares the same single model.
- [ ] Submit and verify the leaderboard score is in line with your local results.

---

## Phase 7: Optional extras

- [ ] **LoRA fine-tuning.** Likely out of reach on Kaggle quota. If you try it:
  - collect successful trajectories from your own runs
  - hold out tasks for validation
  - keep rank at 16-32 to stay small (adapters count toward the 3 GiB limit)
  - check the Rules tab for what external data is allowed
  - with only 129 dev tasks, overfitting is a real risk
- [ ] **Paper track.** Its deadline was Nov 12, so it is probably closed.

---

## Final selection

- [ ] You can select up to 2 final submissions. Choose them deliberately, for example one strongest overall and one that qualifies for the small-model bonus.
- [ ] The prediction track allows one submission per day, so plan your leaderboard checks.

---

## Habits that apply throughout

- Change one variable per run, and log what you changed and the result.
- Read traces offline. It is free and gives the most information.
- Never spend GPU time on a config you have not validated on CPU.
- Save every run's outputs to `/kaggle/working` so nothing is lost when the session ends.

---

## Run log template

| Run | Model | Change from previous | Subset pass rate | Avg time/task | Top failure category | Notes |
|-----|-------|----------------------|------------------|---------------|----------------------|-------|
| 01  |       | baseline             |                  |               |                      |       |
