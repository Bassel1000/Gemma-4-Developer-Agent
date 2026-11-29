import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
tr = json.load(open(path, encoding="utf-8"))
steps = tr.get("steps", [])
print("steps:", len(steps))
for s in steps[-n:]:
    ex = s.get("extra") or {}
    print("step_id=%s source=%s extra_type=%s elapsed=%s" % (
        s.get("step_id"), s.get("source"), ex.get("event_type"), ex.get("elapsed_s")))
    for k in ("tool_calls", "message", "observation", "result"):
        v = s.get(k)
        if v:
            print("   ", k, "=", str(v)[:180].replace("\n", " | "))
print("final_metrics:", tr.get("final_metrics", {}))
