import json
from pathlib import Path
import pandas as pd

root = Path("scratch/kernel_out_run13")
df = pd.read_csv(root / "results" / "matrix.csv")
sc_fail = df[(df["variant"] == "V13_fast1024") & (df["scorable"] == True) & (df["resolved"] == 0)]

print(f"V13 scorable failures: {len(sc_fail)}")
for _, row in sc_fail.sort_values("instance_id").iterrows():
    tid = row["instance_id"]
    tr_path = root / "results" / "V13_fast1024" / "traces" / f"trace_{tid}.json"
    log_path = root / "results" / "V13_fast1024" / "logs" / f"{tid}.log"
    tools = []
    err_msg = ""
    last_tools = []
    wrote_files = []
    edited_files = []
    if tr_path.exists():
        tr = json.loads(tr_path.read_text(encoding="utf-8"))
        for st in tr.get("steps", []):
            for tc in st.get("tool_calls", []) or []:
                fn = tc.get("function_name", "")
                args = tc.get("arguments", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}
                tools.append(fn)
                if fn == "write_file":
                    wrote_files.append(args.get("filepath", "?"))
                elif fn == "edit_file":
                    edited_files.append(args.get("filepath", "?"))
        # check last observation or error
        steps = tr.get("steps", [])
        if steps:
            for st in steps[-4:]:
                obs = st.get("observation", {}) or {}
                for res in obs.get("results", []) or []:
                    content = str(res.get("content", ""))
                    if "BudgetExceeded" in content or "TimeoutExceeded" in content or "error" in content.lower():
                        pass
            last_tools = tools[-6:]
        err_msg = str(tr.get("error", "") or "")
    
    log_tail = ""
    if log_path.exists():
        lt = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        # grab last 8 non-empty lines
        non_empty = [l for l in lt if l.strip()]
        log_tail = " | ".join(non_empty[-4:])[:260]

    print(f"\n--- {tid} (exit={row['test_exit_code']}, calls={int(row['tool_calls'])}, t={row['duration_s']:.1f}s, patch={int(row['patch_chars'])}) ---")
    print(f"  edited={edited_files} wrote={wrote_files}")
    print(f"  last_tools={last_tools}")
    if err_msg:
        print(f"  trace_err={err_msg[:200]}")
    if log_tail:
        print(f"  log_tail={log_tail}")
