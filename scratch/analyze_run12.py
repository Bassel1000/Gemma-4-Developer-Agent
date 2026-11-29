import json
import math
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_latest")
df = pd.read_csv(root / "results" / "matrix.csv")

print("=== SUMMARY (ALL) ===")
print(df.groupby("variant").agg(
    tasks=("instance_id", "count"),
    resolved=("resolved", "sum"),
    scorable=("scorable", "sum"),
    empty=("failed_empty", "sum"),
    free=("free_pass", "sum"),
    mean_calls=("tool_calls", "mean"),
    mean_s=("duration_s", "mean"),
    total_s=("duration_s", "sum"),
).round(2))

print("\n=== UNSCOREABLE ===")
unsc = df[df["scorable"] == False]
if not unsc.empty:
    print(unsc[["variant", "instance_id", "env_reason"]].drop_duplicates("instance_id").to_string(index=False))
else:
    print("None")

sc = df[df["scorable"] == True]
print("\n=== SCORABLE SUMMARY ===")
print(sc.groupby("variant").agg(
    tasks=("instance_id", "count"),
    resolved=("resolved", "sum"),
    empty=("failed_empty", "sum"),
    mean_calls=("tool_calls", "mean"),
    mean_s=("duration_s", "mean"),
).round(2))

v0 = sc[sc["variant"] == "V0_champion"].set_index("instance_id")
v12 = sc[sc["variant"] == "V12_fast1024"].set_index("instance_id")
common = sorted(set(v0.index) & set(v12.index))
wins = [t for t in common if v12.loc[t, "resolved"] == 1 and v0.loc[t, "resolved"] == 0]
losses = [t for t in common if v12.loc[t, "resolved"] == 0 and v0.loc[t, "resolved"] == 1]
both_pass = [t for t in common if v12.loc[t, "resolved"] == 1 and v0.loc[t, "resolved"] == 1]
both_fail = [t for t in common if v12.loc[t, "resolved"] == 0 and v0.loc[t, "resolved"] == 0]
n = len(wins) + len(losses)
p = sum(math.comb(n, k) for k in range(len(wins), n + 1)) / 2**n if n else 1.0
empty_delta = int(v12["failed_empty"].sum() - v0["failed_empty"].sum())
slowdown = float(v12["duration_s"].mean() / v0["duration_s"].mean())

print(f"\nScorable common: {len(common)} | Both pass: {len(both_pass)} | Both fail: {len(both_fail)}")
print(f"Wins ({len(wins)}): {wins}")
print(f"Losses ({len(losses)}): {losses}")
print(f"Net: {len(wins) - len(losses):+d} | sign p={p:.4f} | empty_delta={empty_delta:+d} | slowdown={slowdown:.2f}x")

print("\n=== PER-TASK MATRIX ===")
for tid in sorted(df["instance_id"].unique()):
    r0 = df[(df["instance_id"] == tid) & (df["variant"] == "V0_champion")].iloc[0]
    r12 = df[(df["instance_id"] == tid) & (df["variant"] == "V12_fast1024")].iloc[0]
    tag = ""
    if r0["resolved"] != r12["resolved"]:
        tag = " <-- V12 WIN" if r12["resolved"] else " <-- V0 WIN"
    elif r0["resolved"] == 1:
        tag = " (BOTH PASS)"
    elif not r0["scorable"]:
        tag = " [UNSCORABLE: " + str(r0["env_reason"]) + "]"
    print(
        f"{tid:16s} | sc={int(r0['scorable'])} | "
        f"V0: res={int(r0['resolved'])} exit={str(r0['test_exit_code']):>3s} calls={r0['tool_calls']:2.0f} t={r0['duration_s']:5.1f}s patch={int(r0['patch_chars']):5d} | "
        f"V12: res={int(r12['resolved'])} exit={str(r12['test_exit_code']):>3s} calls={r12['tool_calls']:2.0f} t={r12['duration_s']:5.1f}s patch={int(r12['patch_chars']):5d}{tag}"
    )

print("\n=== TRACE TOKEN METRICS ===")
rows = []
for v in ["V0_champion", "V12_fast1024"]:
    for p_file in sorted((root / "results" / v / "traces").glob("trace_*.json")):
        tid = p_file.stem.replace("trace_", "")
        tr = json.loads(p_file.read_text(encoding="utf-8"))
        fm = tr.get("final_metrics", {})
        rows.append({
            "variant": v,
            "instance_id": tid,
            "steps": fm.get("total_steps", len(tr.get("steps", []))),
            "prompt_toks": fm.get("total_prompt_tokens", 0),
            "comp_toks": fm.get("total_completion_tokens", 0),
            "cached_toks": fm.get("total_cached_tokens", 0),
        })
if rows:
    tdf = pd.DataFrame(rows)
    print(tdf.groupby("variant")[["steps", "prompt_toks", "comp_toks", "cached_toks"]].mean().round(1))

print("\n=== LOG CHECKS (hints guard, warnings, gate) ===")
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
for marker in ["WARNING:", "Stopping before task", "Ignoring ", "UNSCOREABLE", "Coverage:", "Gate:", "GATE FAILED", "GATE PASSED", "blocked_by"]:
    for line in full_stdout.splitlines():
        if marker in line:
            print("LOG:", line[:200])
idx = full_stdout.find("Per-task detail")
if idx != -1:
    print("\n--- STDOUT AROUND GATE ---")
    print(full_stdout[idx:idx + 3000])
