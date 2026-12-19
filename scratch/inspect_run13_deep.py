import json
from pathlib import Path

root = Path("scratch/kernel_out_run13")

# 1. Inspect the 4 empty-patch tasks in detail
empty_ids = ["fastapi_15785", "requests_6757", "rich_3521", "rich_3944"]
print("=== 4 EMPTY-PATCH FAILURES ===")
for tid in empty_ids:
    tr = json.loads((root / "results" / "V13_fast1024" / "traces" / f"trace_{tid}.json").read_text(encoding="utf-8"))
    print(f"\n*** {tid} ***")
    for idx, st in enumerate(tr.get("steps", []), 1):
        tcs = st.get("tool_calls", []) or []
        obs = (st.get("observation", {}) or {}).get("results", []) or []
        for tc, ob in zip(tcs, obs):
            fn = tc.get("function_name", "")
            args = tc.get("arguments", {})
            content = str(ob.get("content", ""))
            status = "ok"
            if '"status": "error"' in content or '"status":"error"' in content:
                status = "ERR: " + content[:120]
            elif fn == "submit_patch":
                status = "SUBMIT: " + content[:120]
            if fn in ("edit_file", "submit_patch") or "ERR" in status or idx <= 3 or idx >= len(tr.get("steps", [])) - 2:
                arg_s = str(args)[:120]
                print(f"  step {idx:2d} {fn:12s} {arg_s} -> {status}")

# 2. Extract FAILED TASK DIAGNOSTICs from stdout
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
idx = full_stdout.find("FAILED TASK DIAGNOSTIC:")
if idx != -1:
    print("\n=== DIAGNOSTICS IN LOG ===")
    print(full_stdout[idx:idx + 12000])
