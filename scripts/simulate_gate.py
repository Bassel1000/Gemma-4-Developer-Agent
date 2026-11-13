"""Offline gate simulation for the Run 8 notebook.

Executes the real generated cells (prompts, variants, analyze, diagnose,
package) from Gemma-4-Developer-Agent.ipynb against a recorded results matrix,
so the promotion gate and the packaging step can be verified locally without a
GPU run, per AGENTS.md (local folder = notes + notebook source maintenance).

Usage:
    python scripts/simulate_gate.py [path/to/matrix.csv]

Scenarios:
  1. replay   - the recorded matrix as-is (Run 7 data by default)
  2. no_gain  - the same matrix with the candidate's only win removed, which
                must exercise the gate-FAILED branch and still emit
                submission.zip holding the 0.20 champion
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
DEFAULT_MATRIX = Path(r"C:\Users\basse\AppData\Local\Temp\opencode\run7_out\results\matrix.csv")

CODE_CELL_INDEX = {"setup": 2, "data": 4, "prompts": 6, "variants": 7,
                   "server": 9, "run": 11, "analyze": 13, "diagnose": 15, "package": 17}


def load_cells():
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = [(c["cell_type"], "".join(c["source"])) for c in nb["cells"]]
    code = {k: cells[i][1] for k, i in CODE_CELL_INDEX.items()}
    for name, src in code.items():
        compile(src, "<cell:%s>" % name, "exec")  # raises SyntaxError on a bad cell
    return code


def make_tasks(df, root):
    """Stand-ins for swegemma task objects: the diagnose cell only reads fields."""
    tasks = []
    for tid in sorted(set(df["instance_id"])):
        tasks.append(types.SimpleNamespace(
            instance_id=tid, repo=str(df[df.instance_id == tid]["repo"].iloc[0]),
            problem_statement="<problem statement for %s>" % tid,
            hints_text="", patch="", test_patch=""))
    return tasks


def run_scenario(name, df, code, workdir):
    workdir.mkdir(parents=True, exist_ok=True)
    subset = [types.SimpleNamespace(instance_id=t) for t in sorted(set(df["instance_id"]))]
    shown = []
    ns = {
        "pd": pd, "display": lambda obj: shown.append(obj),
        "FRAMES": [df.copy()],
        "SUBSET": subset,
        "RESULTS_DIR": workdir / "results", "VARIANT_ROOT": workdir / "variants",
        "WORKING_DIR": workdir,
        "TASKS_PER_REPO": 4, "STOP_AFTER_MINUTES": 660, "SUBSET_SEED": 20261112,
        "MIN_TASKS_FOR_GATE": 12, "MIN_MARGIN": 3, "MAX_SLOWDOWN": 1.875,
        "PROMOTE": "gate", "ONLY_VARIANT": "", "RUN_VARIANTS": "",
        "ALL_TASKS": make_tasks(df, workdir),
        "shutil": __import__("shutil"), "Path": Path,
        "hashlib": __import__("hashlib"), "zipfile": zipfile,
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
    print("\n" + "=" * 100)
    print("SCENARIO: " + name)
    print("=" * 100)
    print(log[-4000:])
    print("--- analysis objects ---")
    for obj in shown:
        print(obj.to_string())
    return ns, log, zip_path, shown


def check(label, ok):
    print(("PASS  " if ok else "FAIL  ") + label)
    return ok


def main():
    matrix_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MATRIX
    if not matrix_path.is_file():
        sys.exit("matrix not found: " + str(matrix_path))
    base = pd.read_csv(matrix_path)
    code = load_cells()
    ok = True

    out_root = ROOT / "gate_sim"
    ns, log, zip_path, shown = run_scenario("replay", base, code, out_root / "replay")

    gate_tbl = next((o for o in shown if isinstance(o, pd.DataFrame) and "qualified" in o.columns), None)
    ok &= check("all code cells compile", True)
    ok &= check("gate table rendered", gate_tbl is not None)
    ok &= check("GATE_PASSED is True (recorded run)", ns["GATE_PASSED"] is True)
    ok &= check("promoted variant is V5_repair", ns["PROMOTE_TARGET"] == "V5_repair")
    ok &= check("required margin relaxed to +1", ns.get("REQUIRED_MARGIN") == 1)
    ok &= check("submission.zip written", zip_path.is_file())
    if zip_path.is_file():
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        ok &= check("submission.zip has agent.yaml at root", "agent.yaml" in names)
        ok &= check("submission.zip has prompts + configs",
                    "prompts/system.md" in names and "configs/sampling.yaml" in names
                    and "eval_config.yaml" in names)
    env_hits = sorted(t for t in set(base["instance_id"])
                      if any(str(r).strip() for r in ns["matrix"][ns["matrix"].instance_id == t]["env_reason"]))
    ok &= check("3 unscoreable tasks flagged: " + ", ".join(env_hits),
                env_hits == ["fastapi_14266", "requests_6629", "requests_7328"])

    specs = ns["VARIANT_SPECS"]
    v5, v6 = specs["V5_repair"]["prompt"], specs["V6_repair2"]["prompt"]
    ok &= check("V5 prompt left byte-identical to the measured Run 7 prompt",
                v5 == ns["REPAIR_PROMPT"])
    ok &= check("V6 = V5 + the four new rules (" + str(len(v6) - len(v5)) + " chars added)",
                len(v6) > len(v5)
                and "failure mode 7" in v6
                and "Copy the issue's wording verbatim" in v6
                and "DELETE the code that transforms it" in v6)
    ok &= check("run order is V0, V6, V5 (candidate before control)",
                ns["ACTIVE_VARIANTS"] == ["V0_champion", "V6_repair2", "V5_repair"])
    ok &= check("V7_budget still available for manual runs", "V7_budget" in specs)
    if gate_tbl is not None:
        champ = next(r for _, r in gate_tbl.iterrows() if r["variant"] == "V5_repair")
        other = next((r for _, r in gate_tbl.iterrows() if r["variant"] != "V5_repair"), None)
        ok &= check("V5 shows 0 regressions", int(champ["regressions"]) == 0)
        ok &= check("failed-empty metric excludes the free pass (V5 delta = -1, not -2)",
                    int(champ["empty_delta"]) == -1)
        ok &= check("V5 qualifies", bool(champ["qualified"]))
        if other is not None:
            ok &= check(str(other["variant"]) + " does not qualify", not bool(other["qualified"]))
        print("\ngate row: " + str(dict(champ)))

    # --- scenario 2: candidate gains nothing -> gate fails, zip still exists ---
    no_gain = base.copy()
    mask = (no_gain.variant == "V5_repair") & (no_gain.instance_id == "rich_3521")
    no_gain.loc[mask, "resolved"] = 0
    ns2, log2, zip2, shown2 = run_scenario("no_gain", no_gain, code, out_root / "no_gain")
    ok &= check("GATE_PASSED is False when nothing improves", ns2["GATE_PASSED"] is False)
    ok &= check("promotion target falls back to V0_champion", ns2["PROMOTE_TARGET"] == "V0_champion")
    ok &= check("submission.zip STILL written on gate failure", zip2.is_file())
    ok &= check("banner warns that it reproduces 0.20", "reproduces 0.20 exactly" in log2)
    if zip2.is_file():
        with zipfile.ZipFile(zip2) as zf:
            inside = zf.read("prompts/system.md").decode("utf-8")
        champion = (ROOT / "prompts" / "champion_020.md").read_text(encoding="utf-8")
        ok &= check("gate-failure zip ships the exact 0.20 champion prompt", inside == champion)
    ok &= check("no submission_gate_failed.zip written",
                not list((out_root / "no_gain").glob("submission_gate_failed.zip")))

    # --- scenario 3: an env signature in ONE variant must not exclude the task ---
    # Guards the unscoreable rule: a patch-caused ModuleNotFoundError in a single
    # variant must not drop the task from the denominator for every variant.
    one = base.copy()
    env_ids = {"fastapi_14266", "requests_6629", "requests_7328"}
    failed_everywhere = [t for t in sorted(set(one.instance_id))
                         if t not in env_ids
                         and bool((one[one.instance_id == t]["resolved"] == 0).all())]
    target = failed_everywhere[0]
    victim = one[(one.instance_id == target) & (one.variant == "V5_repair")].index[0]
    one.loc[victim, "test_output"] = "ModuleNotFoundError: No module named 'zz_not_a_real_module'"
    ns3, log3, zip3, shown3 = run_scenario("one_variant_env", one, code, out_root / "one_variant_env")
    env3 = sorted(t for t in set(one.instance_id)
                  if any(str(r).strip() for r in ns3["matrix"][ns3["matrix"].instance_id == t]["env_reason"]))
    ok &= check("env signature in a single variant does NOT exclude " + target,
                target not in env3)
    ok &= check("the 3 genuinely unscoreable tasks stay excluded",
                env3 == ["fastapi_14266", "requests_6629", "requests_7328"])
    ok &= check("that task stays scorable for every variant",
                bool(ns3["matrix"][ns3["matrix"].instance_id == target]["scorable"].all()))

    # --- both archives must satisfy the official submission contract ---------
    _ilu = importlib.util
    _spec = _ilu.spec_from_file_location("validate_submission",
                                         ROOT / "scripts" / "validate_submission.py")
    _mod = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    for scen_name, scen_zip in (("replay", zip_path), ("no_gain", zip2)):
        dest = out_root / (scen_name + "_extracted")
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        with zipfile.ZipFile(scen_zip) as zf:
            zf.extractall(dest)
        res = _mod.validate_submission_directory(dest)
        ok &= check(scen_name + ": official submission validator passes (single allowed model)",
                    bool(res["valid"]) and res["declared_models"] == ["gemma-4-31b-it-qat-w4a16-ct"])
        if not res["valid"]:
            print("   errors: " + str(res["errors"]))

    print("\n" + ("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
