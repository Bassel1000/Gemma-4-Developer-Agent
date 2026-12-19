import json
from pathlib import Path

root = Path("scratch/kernel_out_run13/results/V13_fast1024/traces")
for tid in ["fastapi_15785", "requests_6757", "rich_3521", "rich_3944"]:
    tr = json.loads((root / f"trace_{tid}.json").read_text(encoding="utf-8"))
    steps = tr.get("steps", [])
    print(f"=== {tid} (steps={len(steps)}) ===")
    for i, st in enumerate(steps):
        src = st.get("source")
        tcs = st.get("tool_calls") or []
        obs = st.get("observation")
        if tcs:
            for tc in tcs:
                fn = tc.get("function_name")
                if fn in ("edit_file", "submit_patch") or i >= len(steps) - 6:
                    print(f"  [{i}] {src} CALL {fn} {str(tc.get('arguments'))[:100]}")
        if obs:
            txt = str(obs)
            if "error" in txt.lower() or "patch_size" in txt or "BudgetExceeded" in txt or i >= len(steps) - 6:
                print(f"  [{i}] {src} OBS {txt[:200]}")
        elif st.get("message") and ("timeout" in str(st.get("message")).lower() or i >= len(steps) - 3):
            print(f"  [{i}] {src} MSG {str(st.get('message'))[:160]}")
