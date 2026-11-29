import json
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_run11")
df = pd.read_csv(root / "results" / "matrix.csv")

print("--- DURATION & CALLS (ALL 16) ---")
print(df.groupby("variant")[["resolved", "tool_calls", "duration_s", "failed_empty"]].agg({
    "resolved": "sum", "tool_calls": "mean", "duration_s": ["mean", "sum"], "failed_empty": "sum"
}))

sc = df[df["scorable"] == True]
print("\n--- SCORABLE ONLY (14 tasks) ---")
print(sc.groupby("variant")[["resolved", "tool_calls", "duration_s", "failed_empty"]].agg({
    "resolved": "sum", "tool_calls": "mean", "duration_s": "mean", "failed_empty": "sum"
}))

lines = (root / "gemma-4-developer-agent-2.log").read_text(encoding="utf-8").splitlines()
stdout = "".join(json.loads(l.lstrip(","))["data"] for l in lines if '"stream_name":"stdout"' in l)
s = stdout.find("Coverage:")
print("\n--- GATE SECTION ---")
print(stdout[s:s+1200])

for tid in ["rich_3521", "rich_3064", "fastapi_15280", "httpx_3672"]:
    tr = json.loads((root / "results" / "V11_frontier" / "traces" / f"trace_{tid}.json").read_text(encoding="utf-8"))
    print(f"\n=== V11_frontier trace {tid} (steps={len(tr['steps'])}) ===")
    for st in tr["steps"]:
        calls = [tc.get("name") for tc in st.get("tool_calls", [])]
        # also show edit_file/write_file/submit_patch results if any
        results = [r.get("name", "") + ":" + str(r.get("result", ""))[:80].replace("\n", " ") for r in st.get("tool_results", [])]
        if any(c in ("edit_file", "write_file", "submit_patch") for c in calls) or st.get("step", 0) >= len(tr["steps"]) - 3:
            print(f"  step {st.get('step')}: tools={calls} results={results}")
