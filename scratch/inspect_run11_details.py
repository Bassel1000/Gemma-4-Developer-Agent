import json
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_run11")
df = pd.read_csv(root / "results" / "matrix.csv")

tr0 = json.loads((root / "results/V11_frontier/traces/trace_rich_3521.json").read_text(encoding="utf-8"))
print("=== SAMPLE STEPS KEYS ===")
for s in tr0["steps"][:8]:
    et = (s.get("extra") or {}).get("event_type")
    el = (s.get("extra") or {}).get("elapsed_s")
    print(s.get("step_id"), s.get("source"), et, el, "keys=", list(s.keys()))
    for k in s:
        if k not in ("step_id", "source", "extra"):
            print("  ", k, "->", str(s[k])[:140].replace("\n", " "))

def summarize_trace(variant, tid):
    tr = json.loads((root / f"results/{variant}/traces/trace_{tid}.json").read_text(encoding="utf-8"))
    print(f"\n=== {variant} | {tid} (steps={len(tr['steps'])}) ===")
    for s in tr["steps"]:
        ex = s.get("extra") or {}
        et = ex.get("event_type", "")
        el = ex.get("elapsed_s", 0)
        if s.get("source") == "agent":
            if "tool_calls" in s:
                for tc in s["tool_calls"]:
                    print(f"  [{s['step_id']} @{el:.1f}s] CALL {tc.get('name')}({str(tc.get('arguments', tc.get('args', '')))[:90]})")
            elif "message" in s:
                print(f"  [{s['step_id']} @{el:.1f}s] MSG({et}): {str(s['message'])[:100].replace(chr(10), ' ')}")
            else:
                print(f"  [{s['step_id']} @{el:.1f}s] AGENT({et}): keys={list(s.keys())}")
        elif s.get("source") == "tool":
            txt = str(s.get("observation", s.get("message", s.get("result", ""))))[:120].replace("\n", " ")
            if "Error" in txt or "error" in txt or "patch" in txt or "edit" in et.lower() or s.get("step_id", 0) >= len(tr["steps"]) - 4:
                print(f"    -> [{s['step_id']} @{el:.1f}s] TOOL({et}): {txt}")

for tid in ["rich_3521", "rich_3064", "fastapi_15280", "httpx_3672"]:
    summarize_trace("V11_frontier", tid)

print("\n=== TEST OUTPUTS FOR FAILED SCORABLE TASKS (V11_frontier) ===")
sc_fail = df[(df["scorable"] == True) & (df["variant"] == "V11_frontier") & (df["resolved"] == 0)]
for _, r in sc_fail.iterrows():
    out = str(r["test_output"] or "")
    tail = "\n".join(out.splitlines()[-10:])
    print(f"\n--- {r['instance_id']} (exit={r['test_exit_code']}, patch={r['patch_chars']}, err={r['error']}) ---")
    print(tail[:700])
