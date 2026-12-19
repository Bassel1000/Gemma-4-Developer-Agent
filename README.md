# Gemma 4 Developer Agent — Competition Archive

[![Kaggle Notebook](https://img.shields.io/badge/Kaggle-Bronze%20Medal%20(40%2B%20Upvotes)-20BEFF?logo=kaggle&logoColor=white)](https://www.kaggle.com/code/basselashraf/gemma-4-developer-agent)
[![Best Private Score](https://img.shields.io/badge/Best%20Private%20Score-0.18-brightgreen)](#leaderboard--experiment-history)
[![Best Public Score](https://img.shields.io/badge/Best%20Public%20Score-0.20-blue)](#leaderboard--experiment-history)

This repository documents our full engineering journey, paired A/B evaluation harness, failure post-mortems, and submission artifacts for the **[Kaggle Gemma 4 Developer Agent](https://www.kaggle.com/competitions/gemma-4-developer-agent/overview)** competition.

> **Final Highlights**
> - **Kaggle Public Notebook**: [Gemma 4 Developer Agent](https://www.kaggle.com/code/basselashraf/gemma-4-developer-agent) earned **40+ upvotes and a Bronze Medal**, now updated to display **Version 8 (Run 10)** — our highest-scoring private submission.
> - **Best Private Leaderboard Score**: **0.18** (Submission #8 / Version 8, Run 10).
> - **Best Public Leaderboard Score**: **0.20** (Submission #1, Run 1).

---

## Competition Overview

The goal of the competition was to configure or post-train a declarative **Gemma 4** software-engineering agent (`submission.zip` with a root `agent.yaml` compiled by `adk-submission`) capable of resolving real Python GitHub issues across repositories such as **FastAPI**, **Requests**, **Rich**, and **HTTPX** inside air-gapped sandboxes on **4 × NVIDIA L4 GPUs** (`gemma-4-31b-it-qat-w4a16-ct`, INT4 quantized, 32,768-token context window).

Rather than tuning blindly against noisy single-submission leaderboard scores, we built a reproducible **paired A/B evaluation harness** in [`scripts/build_notebook.py`](./scripts/build_notebook.py) with:
- **Interleaved task execution** (outer loop over tasks, randomized variant order per task) for exact paired comparisons on the 129-task dev set.
- **Automated environment-failure filtering** (`is_unscoreable_task`) to separate missing test dependencies (`inline_snapshot`, `dirty_equals`, `httpbin` fixture recursion) from true agent failures.
- **Statistical promotion gating** (McNemar paired sign-test, net-win margin, empty-patch regression cap, and latency slowdown ceiling) with offline gate simulation ([`scripts/simulate_gate.py`](./scripts/simulate_gate.py)).

---

## Leaderboard & Experiment History

All 10 official Kaggle submissions and 13 experimental runs:

| # | Submission ID | Date | Run / Architecture | Public LB | Private LB | Key Takeaway |
|---|---|---|---|---|---|---|
| 1 | `57918661` | 2026-11-02 | **Run 1** — Budget-Aware Baseline (`V0_champion`: 30 calls / 8m, 9 tools, 4k think / 8k out) | **0.20** | 0.13 | Strong baseline; became the control incumbent (`prompts/champion_020.md`). |
| 2 | `58032973` | 2026-11-05 | **Run 2** — PRISM-v1 (Graph-First + Two-Anchor + Epistemic Probe) | 0.17 | 0.12 | Graph tool AST payloads and `/tmp/repro.py` traps bloated context. |
| 3 | `58094639` | 2026-11-07 | **Run 3** — PRISM-v2 (Bounded grep + 16k output + Python heredoc fallback) | 0.15 | 0.13 | 16k output tokens inflated turn latency; heredoc escaping caused errors. |
| 4 | `58137051` | 2026-11-08 | **Run 4** — APEX-Clean (6-tool minimal registry, 3k think / 8k out) | 0.18 | 0.13 | Recovered +0.03 by dropping graph tools and restoring 8k output cap. |
| 5 | `58240589` | 2026-11-11 | **Run 5** — Paired A/B v1 (`V0_sample` auto-promoted on 7 tasks) | 0.12 | 0.13 | Proved why small subsets without statistical margin gates cause regressions. |
| — | *(gate blocked)* | 2026-11-12 | **Run 6** — `V0_champion` vs 4 targeted levers (13 tasks) | — | — | Gate blocked promotion (5/13 tie); prevented unverified regression. |
| — | *(gate blocked)* | 2026-11-13 | **Run 7** — `V0_champion` (5/13) vs `V5_repair` (6/13) vs `V7_budget` (4/13) | — | — | Larger 15m budget hurt performance; repair rules recovered regressions. |
| 6 | `58343141` | 2026-11-14 | **Run 8** — Headroom-aware gate + `V6_repair2` (`V0_champion` fallback) | 0.13 | 0.13 | Exposed high run-to-run variance of identical configs on the hidden split. |
| 7 | `58403895` | 2026-11-15 | **Run 9** — 31-task paired eval (`V0_champion` fallback) | 0.17 | 0.12 | Confirmed `V8_repair30` (9/31) & `V9_think8k` (8/31) trailed `V0` (10/31). |
| **8** | **`58527314`** | **2026-11-18** | **Run 10 (Version 8)** — Clean 6-Tool + 40-Call Decoupled Budget (`V10_clean40` vs `V0_champion`, 61 tasks) | **0.13** | **0.18** | **Best Private Score (0.18).** Full 61-task interleaved study; see [Run 10 Post-Mortem](./RUN10_POST_MORTEM_AND_PLANNING_BRIEF.md). |
| — | *(gate blocked)* | 2026-11-24 | **Run 11** — `V11_frontier` (`include_thoughts: false`, 6 tools, 16 curated tasks) | — | — | V0 6/14 vs V11 5/14; stripping thought history did not beat incumbent. |
| 9 | `59052522` | 2026-11-28 | **Run 12** — `V12_fast1024` (`thinking_budget: 1024`, 6 tools, 32 tasks) | 0.18 | 0.13 | V12 beat V0 locally **13/27 vs 11/27 (+2)**, blocked by +1 empty patch. |
| 10 | `59168059` | 2026-11-30 | **Run 13** — Hardened `V13_fast1024` (repro ban + anti-loop + call-16 edit deadline, 32 tasks) | 0.15 | 0.13 | V13 beat V0 locally **14/29 vs 13/29 (+1, 0 losses, 0.94x time, −1 empty)**. |

---

## Key Empirical Findings

1. **Evaluation Variance Dominates Small Prompt Tweaks**: Submitting the exact same `V0_champion` configuration across independent runs yielded Public LB scores ranging from **0.13 to 0.20** and Private LB scores from **0.12 to 0.18**. Single-submission hill-climbing without paired local evaluation is indistinguishable from noise.
2. **Turn Latency & Wall-Clock Physics on INT4 31B**: Under an 8-minute per-task cap, expanding `max_output_tokens` to 16,384 or `thinking_budget` to 8,192 reduced completed turns and increased timeouts. Tightening `thinking_budget` to `1024` (`V12_fast1024`, `V13_fast1024`) improved local dev resolution rates (**13/27** and **14/29** with zero regressions against `V0_champion`).
3. **Graph Tools & Prompt Checklists Can Hurt**: Declaring unused graph tools triggers harness-level Section 6 prompt injection and schema bloat; long defensive prompt checklists (6k+ chars) increased hesitation and empty-patch timeouts.
4. **Statistical Gates & Unscoreable Filtering Matter**: Nearly 15–45% of failed dev tasks in early runs were caused by sandbox test environment issues (`inline_snapshot`, `dirty_equals`, `httpbin` fixture recursion) rather than model errors. Filtering environment-broken tasks and requiring paired statistical significance kept experiments honest.

---

## Repository Structure

```text
├── Gemma-4-Developer-Agent.ipynb            # Version 8 (Run 10) notebook — matches the public Kaggle notebook
├── README.md                                # Project overview and competition summary
├── progress.md                              # Detailed chronological experiment log (Runs 1–13)
├── HARNESS_README.md                        # Complete technical reference for swegemma / adk-submission
├── RUN10_POST_MORTEM_AND_PLANNING_BRIEF.md  # Deep-dive analysis of the 61-task Run 10 experiment
├── prompts/
│   └── champion_020.md                      # Exact system prompt of the 0.20 public / 0.18 private baseline
├── scripts/
│   ├── build_notebook.py                    # Programmatic Kaggle notebook generator
│   ├── simulate_gate.py                     # Offline promotion-gate verification suite
│   ├── validate_submission.py               # Local submission.zip validator
│   └── analyze_run7.py                      # Post-run trace & failure analyzer
├── submission/ & submission_src/            # Declarative agent YAML configs & sampling configs
├── hackathon-paper/                         # Companion paper track manuscript & visual assets
└── scratch/                                 # Saved analysis scripts, run logs, and trajectory outputs
```

---

## Acknowledgments

- Built on the official Kaggle `swegemma` / `adk-submission` starter kit and community baseline inspiration (`flexonafft_budget_aware`, `ryanholbrook_getting_started`).
- Thank you to everyone on Kaggle who upvoted and engaged with the [public notebook](https://www.kaggle.com/code/basselashraf/gemma-4-developer-agent) to help it earn a **Bronze Medal**!
