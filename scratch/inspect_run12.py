import json
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_latest")
df = pd.read_csv(root / "results" / "matrix.csv")

print("--- RICH 3506..3777 ---")
for tid in ["rich_3506", "rich_3521", "rich_3718", "rich_3777"]:
    r0 = df[(df["instance_id"] == tid) & (df["variant"] == "V0_champion")].iloc[0]
    r12 = df[(df["instance_id"] == tid) & (df["variant"] == "V12_fast1024")].iloc[0]
    print(
        f"{tid:16s} | sc={int(r0['scorable'])} | "
        f"V0: res={int(r0['resolved'])} exit={str(r0['test_exit_code']):>3s} calls={r0['tool_calls']:2.0f} t={r0['duration_s']:5.1f}s patch={int(r0['patch_chars']):5d} | "
        f"V12: res={int(r12['resolved'])} exit={str(r12['test_exit_code']):>3s} calls={r12['tool_calls']:2.0f} t={r12['duration_s']:5.1f}s patch={int(r12['patch_chars']):5d}"
    )

print("\n--- EMPTY PATCHES (failed_empty==1) ---")
print(df[df["failed_empty"] == 1][["variant", "instance_id", "scorable", "test_exit_code", "tool_calls", "duration_s", "error"]].to_string(index=False))

print("\n--- TRACE DETAILS FOR V12 LOSSES & EMPTY PATCHES ---")
for tid in ["rich_3521", "rich_3882", "fastapi_15661", "fastapi_15800"]:
    r = df[(df["instance_id"] == tid) & (df["variant"] == "V12_fast1024")].iloc[0]
    print(f"\n=== V12 {tid}: res={r['resolved']} exit={r['test_exit_code']} calls={r['tool_calls']} t={r['duration_s']} err={r['error']} ===")
    tr = json.loads((root / "results" / "V12_fast1024" / "traces" / f"trace_{tid}.json").read_text(encoding="utf-8"))
    for st in tr.get("steps", []):
        calls = st.get("tool_calls", [])
        if calls:
            c_str = ", ".join(f"{c.get('name')}({str(c.get('arguments', {}))[:80]})" for c in calls)
            print(f"  step {st.get('step')}: {c_str}")
        obs = st.get("observation", {}) or {}
        for res in obs.get("results", []):
            content = str(res.get("content", ""))
            # print short summary for edits, writes, submits, or errors
            if any(k in content for k in ("Error", "error", "patch_size", "Budget", "Timeout", "Applied", "exit_code")) or len(calls) == 0:
                print(f"     -> {content[:160].replace(chr(10), ' ')}")
    # Also check agent_patch or log tail
    log_p = root / "results" / "V12_fast1024" / "logs" / f"{tid}.log"
    if log_p.exists():
        txt = log_p.read_text(encoding="utf-8", errors="replace")
        print(f"  [log tail]: {txt[-400:].replace(chr(10), ' | ')}")
