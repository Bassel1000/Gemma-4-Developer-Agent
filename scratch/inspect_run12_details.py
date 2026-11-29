import json
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_latest")
df = pd.read_csv(root / "results" / "matrix.csv")

print("=== SCORABLE FAILED TASKS: TEST OUTPUT / ERROR SUMMARY ===")
sc = df[df["scorable"] == True]
for tid in sorted(sc["instance_id"].unique()):
    r0 = sc[(sc["instance_id"] == tid) & (sc["variant"] == "V0_champion")].iloc[0]
    r12 = sc[(sc["instance_id"] == tid) & (sc["variant"] == "V12_fast1024")].iloc[0]
    if r0["resolved"] == 1 and r12["resolved"] == 1:
        continue
    print(f"\n--- {tid} (V0={int(r0['resolved'])}, V12={int(r12['resolved'])}) ---")
    for label, row in [("V0", r0), ("V12", r12)]:
        if row["resolved"] == 1:
            print(f"  {label}: PASSED (calls={row['tool_calls']:.0f}, t={row['duration_s']}s, patch={int(row['patch_chars'])})")
            continue
        err = "" if pd.isna(row["error"]) else str(row["error"])
        out = "" if pd.isna(row["test_output"]) else str(row["test_output"])
        # get last few non-empty lines of test_output
        lines = [l.strip() for l in out.splitlines() if l.strip()]
        tail = " | ".join(lines[-4:]) if lines else "<no test_output>"
        print(f"  {label}: FAIL exit={row['test_exit_code']} calls={row['tool_calls']:.0f} t={row['duration_s']}s patch={int(row['patch_chars'])} err={err[:100]}")
        print(f"       test_tail: {tail[:260]}")

print("\n=== CHECK RICH_3882 & RICH_3521 & FASTAPI_15800 & FASTAPI_15661 IN DETAIL ===")
for tid in ["rich_3882", "rich_3521", "fastapi_15800", "fastapi_15661"]:
    tr = json.loads((root / "results" / "V12_fast1024" / "traces" / f"trace_{tid}.json").read_text(encoding="utf-8"))
    steps = tr.get("steps", [])
    edits = []
    submits = []
    repeats = {}
    for i, st in enumerate(steps):
        for tc in st.get("tool_calls", []) or []:
            fn = tc.get("function_name") or tc.get("name")
            args = tc.get("arguments", {})
            key = f"{fn}:{json.dumps(args, sort_keys=True)[:120]}"
            repeats[key] = repeats.get(key, 0) + 1
            if fn in ("edit_file", "write_file", "submit_patch"):
                edits.append((i, fn, str(args)[:120]))
        obs = st.get("observation") or {}
        for r in obs.get("results", []) or []:
            c = str(r.get("content", ""))
            if "patch_size" in c or "Error" in c or "not found" in c or "Multiple matches" in c:
                submits.append((i, c[:140].replace("\n", " ")))
    rep_list = [(k, v) for k, v in repeats.items() if v >= 3]
    print(f"\n[{tid}] total_steps={len(steps)}, edits/submits={len(edits)}, repeated>=3={rep_list}")
    for e in edits:
        print("   call:", e)
    for s in submits[-6:]:
        print("   obs :", s)
