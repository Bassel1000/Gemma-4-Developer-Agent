# Gemma 4 Developer Agent Paper Track

## Status

- Baseline Run 1 confirmed on Kaggle leaderboard with score **0.20**.
- Run 2 (PRISM-v1) confirmed on Kaggle leaderboard with score **0.17**. Failure modes: graph tool context bloat, synthetic repro script traps, 8k output token bottleneck.
- Run 3 (PRISM-v2) confirmed on Kaggle leaderboard with score **0.15**. Post-mortem analysis revealed:
  - Graph tool schema pollution: declaring graph tools in `agent.yaml` triggered harness Section 6 injection into prompt, contradicting system instructions and wasting KV cache.
  - Latency inflation: 16k output tokens doubled turn time, causing per-task timeouts.
  - Heredoc escaping trap: bash heredoc scripts generated syntax errors inside JSON tool calls.
- Run 4 (APEX-Clean Architecture) formulated and deployed:
  - Prunes `agent.yaml` to 6 core tools, suppressing all graph prompt injections.
  - Balances sampling (3,072 thinking / 8,192 max output) to restore fast ~1 min/turn execution.
  - Leverages built-in 3-tier matcher (`exact` -> `flexible` -> `regex`) with `read_file` re-anchoring.
  - Enforces mandatory first edit by call 10 and pragmatic tie-breaking rules.
- Readiness gate: **PASSED & ACTIVE**.
- Complete draft of `hackathon-paper/manuscript.md` updated with the empirical ablation matrix and failure analysis.

## Research Contribution Snapshot

- **Paper Title**: *PRISM: Precision Reasoning with Invariant-Anchored Synthesis and Micro-Verification for Resource-Constrained Autonomous Coding Agents*
- **Track**: Gemma 4 Developer Agent Hackathon (Paper Track)
- **Deadline**: November 12, 2026
- **Constraint Limits**: 3,000-word maximum, original and unpublished work.
- **Evaluation Benchmark**: SWE-Gemma (FastAPI, Requests, Rich, HTTPX).
- **Core Contribution**: A systematic epistemic framework enabling quantized open models (Gemma 4 31B W4A16) to perform reliable software repair under strict 32k context and 8-minute computational budgets without requiring proprietary closed APIs.

## Empirical Progression

| Iteration | Public Score | Key Architectural Change | Primary Finding |
|---|---|---|---|
| Community Baseline | **0.20** | Heuristic budget counters | Simple action policy without graph bloat |
| PRISM-v1 | **0.17** | Graph-First + Synthetic Repro Probe | Unfiltered graph dumps saturate context; zero-shot repro scripts fail in INT4 |
| PRISM-v2 | **0.15** | Bounded Grep + In-Situ pytest + 16k tokens + Python fallback | Graph tools still in YAML caused prompt conflict; 16k tokens slowed turns; heredoc syntax errors |
| APEX-Clean | Pending (Ref 58137051) | 6-tool minimal registry + 3k thinking / 8k output + native 3-tier matcher | Zero schema overhead; fast turn latency; action-biased decisiveness |

## Next Research Actions

1. Monitor scoring for Run 3 (`ref: 58094639`).
2. Finalize exact word counts and formatting of `hackathon-paper/manuscript.md` ahead of the Nov 12 deadline.
3. Prepare accompanying figures/diagrams representing the PRISM state machine and ablation chart.
