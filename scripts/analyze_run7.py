"""Analyze the Run 7 Kaggle output.

Usage:
    python scripts/analyze_run7.py [output_dir]

The output directory is the folder downloaded with
`kaggle kernels output basselashraf/gemma-4-developer-agent -p <dir>`.
It should contain `results/matrix.csv` and `results/<variant>/traces/*.json`.

Run 7 tests three variants on the same 13-task subset:
  V0_champion  exact 0.20 config          30 calls / 8 min
  V5_repair    repair prompt + budget     45 calls / 15 min
  V7_budget    champion prompt + budget   45 calls / 15 min
Promotion needs +3 resolved tasks, no empty-patch increase, and <= 1.875x
mean duration.
"""

import json
import re
import sys
from pathlib import Path

import pandas as pd

DEFAULT_DIR = Path(r"C:\Users\basse\AppData\Local\Temp\opencode\kaggle_run7")
CHAMPION = "V0_champion"
MIN_MARGIN = 3
MAX_SLOWDOWN = 1.875
RUN7_VARIANTS = ["V0_champion", "V5_repair", "V7_budget"]


def load_matrix(root: Path) -> pd.DataFrame:
    candidates = [
        root / "results" / "matrix.csv",
        root / "matrix.csv",
    ]
    for path in candidates:
        if path.is_file():
            return pd.read_csv(path)
    raise FileNotFoundError("matrix.csv not found under " + str(root))


def find_log(root: Path):
    for path in sorted(root.glob("*.log")):
        return path
    return None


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
        edits = 0
        submits = 0
        budget_events = 0
        timeout_events = 0
        for step in steps:
            for call in step.get("tool_calls") or []:
                tool_calls += 1
                name = call.get("function_name")
                if name in ("edit_file", "write_file"):
                    edits += 1
                elif name == "submit_patch":
                    submits += 1
            content = (step.get("observation") or {}).get("content") or ""
            if "BudgetExceeded" in content:
                budget_events += 1
            if "TimeoutExceeded" in content:
                timeout_events += 1
        rows.append({
            "variant": variant,
            "task": task,
            "steps": len(steps),
            "tool_calls": tool_calls,
            "edits": edits,
            "submits": submits,
            "prompt_tokens": metrics.get("total_prompt_tokens", 0),
            "completion_tokens": metrics.get("total_completion_tokens", 0),
            "max_prompt_tokens": max(
                [(step.get("metrics") or {}).get("prompt_tokens", 0) or 0 for step in steps] or [0]
            ),
            "budget_events": budget_events,
            "timeout_events": timeout_events,
        })
    return pd.DataFrame(rows)


def failed_task_tail(root: Path, variant: str, task: str, limit: int = 6) -> None:
    path = root / "results" / variant / "traces" / ("trace_" + task + ".json")
    if not path.is_file():
        print("  no trace at " + str(path))
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    steps = data.get("steps", [])
    for step in steps[-limit:]:
        calls = []
        for call in step.get("tool_calls") or []:
            args = call.get("arguments") or {}
            key = args.get("command") or args.get("filepath") or args.get("path") or ""
            calls.append(str(call.get("function_name")) + "(" + str(key)[:90] + ")")
        message = " ".join((step.get("message") or "").split())[:160]
        observation = (step.get("observation") or {}).get("content") or ""
        observation = " ".join(observation.split())[:200]
        print("  step " + str(step.get("step_id")) + " " + str(step.get("source"))
              + " | " + message + " | " + "; ".join(calls) + " -> " + observation)


def extract_diagnostics(root: Path) -> None:
    log_path = find_log(root)
    if log_path is None:
        print("\nNo notebook log found; diagnostics stay in the notebook output.")
        return
    text = log_path.read_text(encoding="utf-8", errors="replace")
    blocks = re.findall(r"FAILED TASK DIAGNOSTIC: (\S+).*?(?=FAILED TASK DIAGNOSTIC: |\Z)", text, re.S)
    task_ids = re.findall(r"FAILED TASK DIAGNOSTIC: (\S+)", text)
    if not task_ids:
        print("\nNo FAILED TASK DIAGNOSTIC blocks in the log.")
        return
    dest = root / "failed_task_diagnostics.txt"
    chunks = []
    for match in re.finditer(r"FAILED TASK DIAGNOSTIC: \S+", text):
        start = match.start()
        chunks.append(text[start:start + 6000])
    dest.write_text("\n\n".join(chunks), encoding="utf-8")
    print("\nDiagnostics for " + str(len(task_ids)) + " failed task(s) written to " + str(dest))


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

    failed = {}
    if CHAMPION not in summary.index:
        print("\nChampion missing from matrix; cannot compute the gate.")
    else:
        champ = summary.loc[CHAMPION]
        champ_tasks = set(matrix[(matrix["variant"] == CHAMPION) & (matrix["resolved"] == 1)]["instance_id"])
        print("\n=== Gate (needs +" + str(MIN_MARGIN) + ", no empty increase, <= "
              + str(MAX_SLOWDOWN) + "x) ===")
        for name in [v for v in RUN7_VARIANTS if v in summary.index and v != CHAMPION]:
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
            failed[name] = sorted(
                matrix[(matrix["variant"] == name) & (matrix["resolved"] == 0)]["instance_id"]
            )
        failed[CHAMPION] = sorted(
            matrix[(matrix["variant"] == CHAMPION) & (matrix["resolved"] == 0)]["instance_id"]
        )

    traces = trace_metrics(root)
    if not traces.empty:
        print("\n=== Trace metrics (mean per task) ===")
        grouped = traces.groupby("variant").agg(
            tasks=("task", "count"),
            steps=("steps", "mean"),
            tool_calls=("tool_calls", "mean"),
            edits=("edits", "mean"),
            submits=("submits", "mean"),
            prompt_tokens=("prompt_tokens", "mean"),
            completion_tokens=("completion_tokens", "mean"),
            max_prompt_tokens=("max_prompt_tokens", "max"),
            budget_events=("budget_events", "sum"),
            timeout_events=("timeout_events", "sum"),
        )
        print(grouped.round(1).to_string())

        print("\n=== Task tails for shared failures ===")
        champ_failed = set(failed.get(CHAMPION, []))
        shared = sorted(champ_failed)
        for task in shared[:4]:
            print("\n-- " + task + " --")
            for name in [v for v in RUN7_VARIANTS if v in summary.index]:
                if task not in set(failed.get(name, [])):
                    print("  " + name + ": resolved")
                    continue
                print("  " + name + ":")
                failed_task_tail(root, name, task, limit=3)

    extract_diagnostics(root)

    print("\n=== Artifacts ===")
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in {".zip", ".csv", ".yaml", ".md", ".txt"}:
            print(str(path.relative_to(root)) + " (" + str(path.stat().st_size) + " bytes)")


if __name__ == "__main__":
    main()
