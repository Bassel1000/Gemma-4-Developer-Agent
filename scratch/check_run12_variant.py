"""Offline validation of the Run 12 (V12_fast1024) variant, per the mission steps.

Execs the regenerated notebook's prompts+variants code cells, writes the V12_fast1024
variant to a temp dir, asserts the YAML contract, zips it, and runs
scripts/validate_submission.py on the extracted archive.
"""
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import yaml

ROOT = Path(r"D:\Kaggle\Gemma-4-Developer-Agent")
NOTEBOOK = ROOT / "Gemma-4-Developer-Agent.ipynb"
CODE_CELL_INDEX = {"prompts": 6, "variants": 7}

failures = []


def check(label, ok):
    print(("PASS  " if ok else "FAIL  ") + label)
    if not ok:
        failures.append(label)


def main():
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = [(c["cell_type"], "".join(c["source"])) for c in nb["cells"]]
    code = {k: cells[i][1] for k, i in CODE_CELL_INDEX.items()}

    ns = {
        "ROOT": ROOT,
        "VARIANT_ROOT": Path(tempfile.mkdtemp(prefix="v12_test_")),
        "STOP_AFTER_MINUTES": 360,
        "ACTIVE_VARIANTS": ["V12_fast1024"],
        "MAX_TASKS": 0,
        "ONLY_VARIANT": "",
        "RUN_VARIANTS": "",
        "PROMOTE": "gate",
        "shutil": __import__("shutil"),
        "Path": Path,
    }
    for name in ("prompts", "variants"):
        exec(compile(code[name], "<cell:%s>" % name, "exec"), ns)

    dest = ns["write_variant"]("V12_fast1024", ns["VARIANT_SPECS"]["V12_fast1024"])

    import importlib.util
    _spec = importlib.util.spec_from_file_location("validate_submission", ROOT / "scripts" / "validate_submission.py")
    vs = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(vs)
    _agent_cls = type("AgentLoader", (yaml.SafeLoader,), {})
    _agent_cls.add_constructor("!include", vs.build_include_constructor(dest))
    agent = yaml.load((dest / "agent.yaml").read_text(encoding="utf-8"), Loader=_agent_cls)
    check("agent.yaml tools == the 6 non-graph tools",
          agent.get("tools") == ["run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch"])
    check("agent.yaml model == gemma-4-31b-it-qat-w4a16-ct",
          agent.get("model") == "gemma-4-31b-it-qat-w4a16-ct")

    sampling = yaml.safe_load((dest / "configs" / "sampling.yaml").read_text(encoding="utf-8"))
    check("sampling.yaml thinking_budget == 1024", sampling.get("thinking_config", {}).get("thinking_budget") == 1024)
    check("sampling.yaml include_thoughts == true", sampling.get("thinking_config", {}).get("include_thoughts") is True)
    check("sampling.yaml max_output_tokens == 8192", sampling.get("max_output_tokens") == 8192)
    check("sampling.yaml temperature == 0.2", sampling.get("temperature") == 0.2)

    ev = yaml.safe_load((dest / "eval_config.yaml").read_text(encoding="utf-8"))
    check("eval_config timeout_seconds == 90", ev.get("evaluation", {}).get("timeout_seconds") == 90)
    check("eval_config max_tool_calls == 40", ev.get("evaluation", {}).get("max_tool_calls") == 40)
    check("eval_config max_time_minutes == 8", ev.get("evaluation", {}).get("max_time_minutes") == 8)
    check("eval_config max_turns == 80", ev.get("evaluation", {}).get("max_turns") == 80)

    sysmd = (dest / "prompts" / "system.md").read_text(encoding="utf-8")
    tail = sysmd.rstrip()[-60:]
    print("system.md tail:", repr(tail))
    check("system.md ends with {problem_description}", sysmd.rstrip().endswith("{problem_description}"))
    check("system.md contains {hints?}", "{hints?}" in sysmd)
    check("system.md has the frontier marker", "40 tool calls, 8 minutes" in sysmd)

    # Package the temp dir as a test zip and validate it.
    zip_path = Path(tempfile.mkdtemp(prefix="v12_zip_")) / "submission.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(dest.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(dest).as_posix())
    extract = Path(tempfile.mkdtemp(prefix="v12_extract_"))
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(extract)

    res = vs.validate_submission_directory(extract)
    check("validate_submission: valid=True", res["valid"] is True)
    check("validate_submission: declared model ok", res.get("declared_models") == ["gemma-4-31b-it-qat-w4a16-ct"])
    if not res["valid"]:
        print("errors:", res["errors"])

    print("\n" + ("ALL V12_fast1024 CHECKS PASSED" if not failures else "FAILURES: %s" % failures))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
