"""Offline gate simulation for the Run 14 notebook.

Executes the real generated cells (prompts, variants, analyze, diagnose,
package) from Gemma-4-Developer-Agent.ipynb against synthetic and recorded
results matrices, verifying:
1. All code cells compile cleanly.
2. The paired sign-test and net-win gate qualifies a winning candidate (V14_think2048).
3. The gate fails and falls back to V0_champion when a candidate does not gain.
4. submission.zip is always produced and satisfies the official submission contract.
5. Unscoreable environment tasks are correctly filtered.
"""

import importlib.util
import json
import shutil
import sys
import types
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK = ROOT / "Gemma-4-Developer-Agent.ipynb"

CODE_CELL_INDEX = {
    "setup": 2, "data": 4, "prompts": 6, "variants": 7,
    "server": 9, "run": 11, "analyze": 13, "diagnose": 15, "package": 17
}


def load_cells():
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = [(c["cell_type"], "".join(c["source"])) for c in nb["cells"]]
    code = {k: cells[i][1] for k, i in CODE_CELL_INDEX.items()}
    for name, src in code.items():
        compile(src, "<cell:%s>" % name, "exec")  # raises SyntaxError on bad cell
    return code


def make_tasks(df):
    tasks = []
    for tid in sorted(set(df["instance_id"])):
        tasks.append(types.SimpleNamespace(
            instance_id=tid,
            repo=str(df[df.instance_id == tid]["repo"].iloc[0]),
            problem_statement="<problem statement for %s>" % tid,
            hints_text="", patch="", test_patch=""
        ))
    return tasks


def run_scenario(name, df, code, workdir):
    workdir.mkdir(parents=True, exist_ok=True)
    all_t = make_tasks(df)
    shown = []
    ns = {
        "pd": pd,
        "display": lambda obj: shown.append(obj),
        "ROWS": df.to_dict(orient="records"),
        "DISABLED": {},
        "RESULTS_DIR": workdir / "results",
        "VARIANT_ROOT": workdir / "variants",
        "WORKING_DIR": workdir,
        "TASKS_PER_REPO": 4,
        "STOP_AFTER_MINUTES": 640,
        "MAX_TASKS": 0,
        "SUBSET_SEED": 20261112,
        "MIN_COMMON_TASKS": 24,
        "MIN_NET_WINS": 3,
        "GATE_ALPHA": 0.15,
        "MAX_SLOWDOWN": 1.25,
        "CONTROLS": ("V0_champion", "V0_replicate"),
        "HIDDEN_TASKS_ESTIMATE": 129,
        "OFFICIAL_LIMIT_HOURS": 12.0,
        "DIAG_MAX": 8,
        "PROMOTE": "gate",
        "ONLY_VARIANT": "",
        "RUN_VARIANTS": "",
        "ALL_TASKS": all_t,
        "TASK_ORDER": all_t,
        "shutil": __import__("shutil"),
        "Path": Path,
        "hashlib": __import__("hashlib"),
        "zipfile": zipfile,
    }
    for key in ("RESULTS_DIR", "VARIANT_ROOT"):
        ns[key].mkdir(parents=True, exist_ok=True)

    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        for name_ in ("prompts", "variants", "analyze", "diagnose", "package"):
            exec(compile(code[name_], "<cell:%s>" % name_, "exec"), ns)
    log = buf.getvalue()

    zip_path = workdir / "submission.zip"
    print("\n" + "=" * 80)
    print("SCENARIO: " + name)
    print("=" * 80)
    print(log[-2000:])
    return ns, log, zip_path, shown


def check(label, ok):
    print(("PASS  " if ok else "FAIL  ") + label)
    return ok


def build_test_df():
    # 24 tasks: 3 unscoreable, 21 scoreable
    tasks = []
    repos = ["fastapi", "requests", "rich", "httpx"]
    for i in range(1, 25):
        tid = f"task_{i:02d}"
        repo = repos[i % len(repos)]
        # Task 1: unscoreable (missing inline_snapshot)
        # Task 2: unscoreable (fixture loop)
        is_env1 = (i == 1)
        is_env2 = (i == 2)
        env_text = "ModuleNotFoundError: No module named 'inline_snapshot'" if is_env1 else (
            "recursive dependency involving fixture 'httpbin'" if is_env2 else ""
        )

        # Baseline champion resolves tasks 3..10 (8 tasks)
        c_res = 0 if (is_env1 or is_env2) else (1 if 3 <= i <= 10 else 0)
        tasks.append({
            "variant": "V0_champion", "instance_id": tid, "repo": repo,
            "resolved": c_res, "test_exit_code": 0 if c_res else 1,
            "patch_chars": 500 if c_res else 0, "tool_calls": 22,
            "duration_s": 240.0, "error": "", "test_output": env_text
        })

        # Candidate V14_think2048 resolves champion's 8 + 4 extra (tasks 11..14) -> 12 tasks (4 wins, 0 losses)
        k_res = 0 if (is_env1 or is_env2) else (1 if 3 <= i <= 14 else 0)
        tasks.append({
            "variant": "V14_think2048", "instance_id": tid, "repo": repo,
            "resolved": k_res, "test_exit_code": 0 if k_res else 1,
            "patch_chars": 400 if k_res else 0, "tool_calls": 25,
            "duration_s": 220.0, "error": "", "test_output": env_text
        })
    return pd.DataFrame(tasks)


def main():
    code = load_cells()
    ok = True
    out_root = ROOT / "gate_sim"
    base_df = build_test_df()

    # --- Scenario 1: Candidate clears gate (pass_promo) ---
    ns1, log1, zip1, shown1 = run_scenario("pass_promo", base_df, code, out_root / "pass_promo")
    ok &= check("all code cells compile", True)
    ok &= check("GATE_PASSED is True on clear win", ns1["GATE_PASSED"] is True)
    ok &= check("promoted variant is V14_think2048", ns1["PROMOTE_TARGET"] == "V14_think2048")
    ok &= check("submission.zip written", zip1.is_file())
    if zip1.is_file():
        with zipfile.ZipFile(zip1) as zf:
            names = zf.namelist()
            inside_prompt = zf.read("prompts/system.md").decode("utf-8")
        ok &= check("submission.zip has agent.yaml at root", "agent.yaml" in names)
        ok &= check("promoted zip contains FRONTIER_PROMPT", "Budget: 40 tool calls, 8 minutes" in inside_prompt)

    # --- Scenario 2: Candidate gains nothing (no_gain) ---
    no_gain_df = base_df.copy()
    # Flip candidate's wins to losses/ties
    mask = (no_gain_df["variant"] == "V14_think2048") & (no_gain_df["instance_id"].isin(["task_11", "task_12", "task_13", "task_14"]))
    no_gain_df.loc[mask, "resolved"] = 0
    ns2, log2, zip2, shown2 = run_scenario("no_gain", no_gain_df, code, out_root / "no_gain")
    ok &= check("GATE_PASSED is False when candidate does not beat champion", ns2["GATE_PASSED"] is False)
    ok &= check("promotion target falls back to V0_champion", ns2["PROMOTE_TARGET"] == "V0_champion")
    ok &= check("submission.zip STILL written on gate failure", zip2.is_file())
    if zip2.is_file():
        with zipfile.ZipFile(zip2) as zf:
            inside_prompt = zf.read("prompts/system.md").decode("utf-8")
        champion_text = (ROOT / "prompts" / "champion_020.md").read_text(encoding="utf-8")
        ok &= check("gate-failure zip contains exact champion prompt", inside_prompt == champion_text)

    # --- Scenario 3: Single-variant env error must NOT exclude task ---
    single_env_df = base_df.copy()
    # Add an env error only to candidate on task_05 (which champion solved)
    idx = single_env_df[(single_env_df.instance_id == "task_05") & (single_env_df.variant == "V14_think2048")].index[0]
    single_env_df.loc[idx, "test_output"] = "ModuleNotFoundError: No module named 'fake_module'"
    ns3, log3, zip3, shown3 = run_scenario("single_variant_env", single_env_df, code, out_root / "single_env")
    env_by_task = ns3.get("_env_by_task", {})
    ok &= check("task_05 NOT excluded as unscoreable", "task_05" not in env_by_task)
    ok &= check("two real env tasks ARE excluded", sorted(env_by_task.keys()) == ["task_01", "task_02"])

    # --- Verify submissions satisfy the official submission contract ---
    _ilu = importlib.util
    _spec = _ilu.spec_from_file_location("validate_submission", ROOT / "scripts" / "validate_submission.py")
    _mod = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    for sname, szip in [("pass_promo", zip1), ("no_gain", zip2)]:
        dest = out_root / (sname + "_extracted")
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        with zipfile.ZipFile(szip) as zf:
            zf.extractall(dest)
        res = _mod.validate_submission_directory(dest)
        ok &= check(f"{sname}: validate_submission passes", bool(res["valid"]) and res["declared_models"] == ["gemma-4-31b-it-qat-w4a16-ct"])

    print("\n" + ("ALL SIMULATION CHECKS PASSED" if ok else "SOME CHECKS FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
