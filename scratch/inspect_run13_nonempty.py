import json
from pathlib import Path

root = Path("scratch/kernel_out_run13/results/V13_fast1024/traces")
tids = [
    "fastapi_14186", "httpx_3672", "rich_3772",
    "requests_7205", "requests_7309", "requests_7315",
    "rich_3296", "rich_3130", "fastapi_13920", "fastapi_15763", "requests_7427"
]

for tid in tids:
    tr = json.loads((root / f"trace_{tid}.json").read_text(encoding="utf-8"))
    steps = tr.get("steps", [])
    edits = []
    cmds = []
    submits = []
    for i, st in enumerate(steps):
        for tc in st.get("tool_calls") or []:
            fn = tc.get("function_name")
            args = tc.get("arguments") or {}
            if fn == "edit_file":
                edits.append((i, args.get("filepath")))
            elif fn == "run_command":
                cmds.append((i, str(args.get("command", ""))[:100]))
            elif fn == "submit_patch":
                submits.append(i)
    # Find last 2 run_command observations
    cmd_obs = []
    for i, st in enumerate(steps):
        obs = st.get("observation")
        if obs and isinstance(obs, dict):
            for r in obs.get("results") or []:
                c = str(r.get("content", ""))
                if '"stdout"' in c or '"error_type"' in c:
                    cmd_obs.append((i, c[:180]))
    print(f"=== {tid} (steps={len(steps)}) ===")
    print(f"  edits: {edits}")
    print(f"  submits: {submits}")
    print(f"  last 3 cmds: {cmds[-3:]}")
    if cmd_obs:
        print(f"  last cmd obs: {cmd_obs[-1]}")
