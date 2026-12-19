import hashlib
import json
import math
import zipfile
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_run13")
print("promote_src dirs:", [p.name for p in (root / "promote_src").iterdir()])
zp = root / "submission.zip"
print("submission.zip size:", zp.stat().st_size, "sha256:", hashlib.sha256(zp.read_bytes()).hexdigest())
with zipfile.ZipFile(zp) as zf:
    print("zip files:", zf.namelist())

df = pd.read_csv(root / "results" / "matrix.csv")

print("\n=== SUMMARY (ALL) ===")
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
v13 = sc[sc["variant"] == "V13_fast1024"].set_index("instance_id")
common = sorted(set(v0.index) & set(v13.index))
wins = [t for t in common if v13.loc[t, "resolved"] == 1 and v0.loc[t, "resolved"] == 0]
losses = [t for t in common if v13.loc[t, "resolved"] == 0 and v0.loc[t, "resolved"] == 1]
both_pass = [t for t in common if v13.loc[t, "resolved"] == 1 and v0.loc[t, "resolved"] == 1]
both_fail = [t for t in common if v13.loc[t, "resolved"] == 0 and v0.loc[t, "resolved"] == 0]
n = len(wins) + len(losses)
p = sum(math.comb(n, k) for k in range(len(wins), n + 1)) / 2**n if n else 1.0
empty_delta = int(v13["failed_empty"].sum() - v0["failed_empty"].sum())
slowdown = float(v13["duration_s"].mean() / v0["duration_s"].mean())

print(f"\nScorable common: {len(common)} | Both pass: {len(both_pass)} | Both fail: {len(both_fail)}")
print(f"Wins ({len(wins)}): {wins}")
print(f"Losses ({len(losses)}): {losses}")
print(f"Net: {len(wins) - len(losses):+d} | sign p={p:.4f} | empty_delta={empty_delta:+d} | slowdown={slowdown:.2f}x")

print("\n=== PER-TASK MATRIX ===")
for tid in sorted(df["instance_id"].unique()):
    r0 = df[(df["instance_id"] == tid) & (df["variant"] == "V0_champion")].iloc[0]
    r13 = df[(df["instance_id"] == tid) & (df["variant"] == "V13_fast1024")].iloc[0]
    tag = ""
    if r0["resolved"] != r13["resolved"]:
        tag = " <-- V13 WIN" if r13["resolved"] else " <-- V0 WIN"
    elif r0["resolved"] == 1:
        tag = " (BOTH PASS)"
    elif not r0["scorable"]:
        tag = " [UNSCORABLE: " + str(r0["env_reason"]) + "]"
    print(
        f"{tid:16s} | sc={int(r0['scorable'])} | "
        f"V0: res={int(r0['resolved'])} exit={str(r0['test_exit_code']):>3s} calls={r0['tool_calls']:2.0f} t={r0['duration_s']:5.1f}s patch={int(r0['patch_chars']):5d} | "
        f"V13: res={int(r13['resolved'])} exit={str(r13['test_exit_code']):>3s} calls={r13['tool_calls']:2.0f} t={r13['duration_s']:5.1f}s patch={int(r13['patch_chars']):5d}{tag}"
    )

print("\n=== LOG CHECKS ===")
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
for marker in ["WARNING:", "Stopping before task", "Ignoring ", "UNSCOREABLE", "Coverage:", "Gate:", "GATE FAILED", "GATE PASSED", "blocked_by", "Promoted variant:", "Gate passed:"]:
    for line in full_stdout.splitlines():
        if marker in line:
            print("LOG:", line[:220])
idx = full_stdout.find("Per-task detail")
if idx != -1:
    print("\n--- STDOUT AROUND GATE ---")
    print(full_stdout[idx:idx + 3500])
