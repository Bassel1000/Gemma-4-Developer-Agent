import json
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_run11")
df = pd.read_csv(root / "results" / "matrix.csv")

print("=== SUMMARY ===")
print(df.groupby("variant").agg({
    "resolved": ["count", "sum", "mean"],
    "scorable": ["sum"],
    "tool_calls": ["mean", "max"],
    "duration_s": ["mean", "sum"],
    "patch_chars": ["mean"],
    "failed_empty": ["sum"],
    "free_pass": ["sum"],
}))

print("\n=== ENV REASONS ===")
unsc = df[df["scorable"] == False]
if not unsc.empty:
    print(unsc[["variant", "instance_id", "env_reason"]].to_string())
else:
    print("None")

print("\n=== PER-TASK MATRIX ===")
piv = df.pivot(index="instance_id", columns="variant", values="resolved")
for tid in piv.index:
    v0 = df[(df["instance_id"] == tid) & (df["variant"] == "V0_champion")].iloc[0]
    v11 = df[(df["instance_id"] == tid) & (df["variant"] == "V11_frontier")].iloc[0]
    mark = ""
    if v0["resolved"] != v11["resolved"]:
        mark = " <--- V11 WIN" if v11["resolved"] else " <--- V0 WIN"
    elif v0["resolved"] == 1:
        mark = " (BOTH PASS)"
    print(
        f"{tid:16s} | sc={int(v0['scorable'])} | "
        f"V0: res={v0['resolved']} exit={str(v0['test_exit_code']):>3s} calls={v0['tool_calls']:2.0f} t={v0['duration_s']:5.1f}s patch={v0['patch_chars']:4d} | "
        f"V11: res={v11['resolved']} exit={str(v11['test_exit_code']):>3s} calls={v11['tool_calls']:2.0f} t={v11['duration_s']:5.1f}s patch={v11['patch_chars']:4d}{mark}"
    )

print("\n=== TRACE TOKEN METRICS ===")
rows = []
for v in ["V0_champion", "V11_frontier"]:
    for p in sorted((root / "results" / v / "traces").glob("trace_*.json")):
        tid = p.stem.replace("trace_", "")
        tr = json.loads(p.read_text(encoding="utf-8"))
        fm = tr.get("final_metrics", {})
        rows.append({
            "variant": v,
            "instance_id": tid,
            "steps": fm.get("total_steps", len(tr.get("steps", []))),
            "prompt_toks": fm.get("total_prompt_tokens", 0),
            "comp_toks": fm.get("total_completion_tokens", 0),
            "cached_toks": fm.get("total_cached_tokens", 0),
        })
tdf = pd.DataFrame(rows)
print(tdf.groupby("variant")[["steps", "prompt_toks", "comp_toks", "cached_toks"]].mean().round(1))

print("\n=== LOG TAIL (GATE & SUMMARY) ===")
log_lines = (root / "gemma-4-developer-agent-2.log").read_text(encoding="utf-8").splitlines()
out_lines = []
for line in log_lines:
    if '"stream_name":"stdout"' in line:
        try:
            obj = json.loads(line.lstrip(","))
            out_lines.append(obj["data"])
        except Exception:
            pass
full_stdout = "".join(out_lines)
idx = full_stdout.find("Per-task detail")
if idx == -1:
    idx = max(0, len(full_stdout) - 6000)
print(full_stdout[idx:idx+4000])
print("--- END OF STDOUT ---")
print(full_stdout[-2500:])
