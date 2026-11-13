"""Analyze the Run 6 Kaggle output.

Usage:
    python scripts/analyze_run6.py [output_dir]

The output directory is the folder downloaded with
`kaggle kernels output basselashraf/gemma-4-developer-agent -p <dir>`.
It should contain `results/matrix.csv` and `results/<variant>/traces/*.json`.
"""

import json
import sys
from pathlib import Path

import pandas as pd

DEFAULT_DIR = Path(r"C:\Users\basse\AppData\Local\Temp\opencode\kaggle_run6")
CHAMPION = "V0_champion"
MIN_MARGIN = 3
MAX_SLOWDOWN = 1.20


def load_matrix(root: Path) -> pd.DataFrame:
    candidates = [
        root / "results" / "matrix.csv",
        root / "matrix.csv",
    ]
    for path in candidates:
        if path.is_file():
            return pd.read_csv(path)
    raise FileNotFoundError("matrix.csv not found under " + str(root))


def trace_metrics(root: Path) -> pd.DataFrame:
    rows = []
    for path in sorted((root / "results").glob("*/traces/*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            print("Could not read " + str(path) + ": " + str(exc))
            continue
        variant = path.parts[-3]
        task = path.stem.replace("trace_", "")
        metrics = data.get("final_metrics", {})
        steps = data.get("steps", [])
        tool_calls = 0
        max_prompt = 0
        errors = []
        for step in steps:
            tool_calls += len(step.get("tool_calls") or [])
            max_prompt = max(max_prompt, (step.get("metrics") or {}).get("prompt_tokens", 0) or 0)
            content = (step.get("observation") or {}).get("content") or ""
            if "BudgetExceeded" in content:
                errors.append("BudgetExceeded")
            elif "TimeoutExceeded" in content:
                errors.append("TimeoutExceeded")
        rows.append({
            "variant": variant,
            "task": task,
            "steps": len(steps),
            "tool_calls": tool_calls,
            "prompt_tokens": metrics.get("total_prompt_tokens", 0),
            "completion_tokens": metrics.get("total_completion_tokens", 0),
            "cached_tokens": metrics.get("total_cached_tokens", 0),
            "max_prompt_tokens": max_prompt,
            "budget_events": errors.count("BudgetExceeded"),
            "timeout_events": errors.count("TimeoutExceeded"),
        })
    return pd.DataFrame(rows)


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    print("Output directory: " + str(root))

    matrix = load_matrix(root)
    matrix["resolved"] = pd.to_numeric(matrix["resolved"], errors="coerce").fillna(0).astype(int)
    matrix["patch_chars"] = pd.to_numeric(matrix["patch_chars"], errors="coerce").fillna(0).astype(int)

    summary = matrix.groupby("variant").agg(
        tasks=("instance_id", "count"),
        resolved=("resolved", "sum"),
        empty_patch=("patch_chars", lambda s: int((s == 0).sum())),
        mean_calls=("tool_calls", "mean"),
        mean_seconds=("duration_s", "mean"),
    )
    summary["resolve_rate"] = (summary["resolved"] / summary["tasks"]).round(3)
    print("\n=== Summary ===")
    print(summary.to_string())

    print("\n=== Per-task pivot (1 = resolved, -1 = missing) ===")
    print(matrix.pivot(index="instance_id", columns="variant", values="resolved").fillna(-1).astype(int).to_string())

    if CHAMPION not in summary.index:
        print("\nChampion missing from matrix; cannot compute the gate.")
    else:
        champ = summary.loc[CHAMPION]
        champ_tasks = set(matrix[(matrix["variant"] == CHAMPION) & (matrix["resolved"] == 1)]["instance_id"])
        print("\n=== Gate ===")
        for name in [v for v in summary.index if v != CHAMPION]:
            row = summary.loc[name]
            cand_tasks = set(matrix[(matrix["variant"] == name) & (matrix["resolved"] == 1)]["instance_id"])
            wins = sorted(cand_tasks - champ_tasks)
            losses = sorted(champ_tasks - cand_tasks)
            margin = int(row["resolved"] - champ["resolved"])
            empty_delta = int(row["empty_patch"] - champ["empty_patch"])
            slowdown = float(row["mean_seconds"]) / float(champ["mean_seconds"]) if champ["mean_seconds"] else 99.0
            qualified = (
                int(row["tasks"]) == int(champ["tasks"])
                and margin >= MIN_MARGIN
                and empty_delta <= 0
                and slowdown <= MAX_SLOWDOWN
            )
            print(
                f"{name:12s} resolved={int(row['resolved']):2d} margin={margin:+d} "
                f"empty_delta={empty_delta:+d} slowdown={slowdown:.2f}x qualified={qualified}"
            )
            print("  wins:   " + (", ".join(wins) if wins else "-"))
            print("  losses: " + (", ".join(losses) if losses else "-"))

    traces = trace_metrics(root)
    if not traces.empty:
        print("\n=== Trace metrics (mean per task) ===")
        grouped = traces.groupby("variant").agg(
            tasks=("task", "count"),
            steps=("steps", "mean"),
            tool_calls=("tool_calls", "mean"),
            prompt_tokens=("prompt_tokens", "mean"),
            completion_tokens=("completion_tokens", "mean"),
            cached_tokens=("cached_tokens", "mean"),
            max_prompt_tokens=("max_prompt_tokens", "max"),
            budget_events=("budget_events", "sum"),
            timeout_events=("timeout_events", "sum"),
        )
        print(grouped.round(1).to_string())

    print("\n=== Artifacts ===")
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in {".zip", ".csv", ".yaml", ".md"}:
            print(str(path.relative_to(root)) + " (" + str(path.stat().st_size) + " bytes)")


if __name__ == "__main__":
    main()
