"""Replace "I reviewed the survivors by hand" with a measurement.

For every mutant that survived the test suite, run reference.py and the mutant on N fresh fuzzed inputs
(different seed from the generator). Outcomes:
  - DIVERGES: an input distinguishes mutant from reference. That input is run on real GnuCOBOL; if COBOL agrees with
    reference.py it is appended to tests_generated.json (a real test gap, now closed). If COBOL disagrees with
    reference.py, the reference itself is wrong and the script says so.
  - NO DIVERGENCE in N inputs: classified "likely equivalent" (evidence, not proof).
Writes samples/<id>/survivors.json. Usage: python scripts/equivalence_check.py payroll tablestats [--n 150]
"""
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from backend.app.analysis.cobol import analyze_cobol  # noqa: E402
from backend.app.analysis.testgen import candidates  # noqa: E402
from backend.app.samples import load_sample  # noqa: E402
from backend.app.verify.cobol_live import LiveReference  # noqa: E402
from backend.app.verify.differential import normalize  # noqa: E402
from backend.app.verify.sandbox import run_python  # noqa: E402
from mutation_test import HELPERS, mutants  # noqa: E402


def out(code, stdin):
    r = run_python(code, stdin, 1)
    return normalize(r.stdout) + ("|ERR" if r.returncode else "")


def check(sid: str, n: int):
    s = load_sample(sid)
    if any("files" in t for t in s["tests"]):
        return None
    ref = (ROOT / "samples" / sid / "reference.py").read_text()
    prev = json.loads((ROOT / "samples" / sid / "mutation_generated.json").read_text())
    dead = set(prev["survivors"])
    marker = next(l for l in ref.split("\n") if l.startswith("from cobol_rt"))
    todo = []
    for label, code in mutants(ref):
        if label in dead:
            code = code.replace(marker, marker + "\n" + HELPERS, 1)
            todo.append((label, code))
    an = analyze_cobol(s["source"], s["copybooks"])
    inputs = candidates(an, s["source"], n=n, seed=1234)
    random.Random(5).shuffle(inputs)
    inputs = inputs[:n]
    expected = {i: out(ref, i) for i in inputs}

    def one(m):
        label, code = m
        for i in inputs:
            if out(code, i) != expected[i]:
                return label, i
        return label, None

    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, todo))
    live = LiveReference(s["source"], s["copybooks"])
    live.run_timeout = 1
    gen_path = ROOT / "samples" / sid / "tests_generated.json"
    gold_path = ROOT / "samples" / sid / "golden_generated.json"
    tests = json.loads(gen_path.read_text()) if gen_path.exists() else []
    golden = json.loads(gold_path.read_text()) if gold_path.exists() else {}
    report = {"sample": sid, "fuzz_inputs": len(inputs), "diverged": [], "likely_equivalent": [], "reference_bugs": []}
    added = set()
    for label, stdin in res:
        if stdin is None:
            report["likely_equivalent"].append(label)
            continue
        cobol = normalize(live.run({"name": "x", "stdin": stdin}).stdout)
        if cobol != expected[stdin]:
            report["reference_bugs"].append({"mutant": label, "stdin": stdin, "cobol": cobol, "reference": expected[stdin]})
            continue
        report["diverged"].append({"mutant": label, "stdin": stdin})
        if stdin not in added and all(t["stdin"] != stdin for t in tests):
            name = f"gap_{len(tests):03d}"
            tests.append({"name": name, "stdin": stdin})
            golden[name] = cobol
            added.add(stdin)
    live.close()
    gen_path.write_text(json.dumps(tests, indent=1))
    gold_path.write_text(json.dumps(golden, indent=1))
    report["tests_added"] = len(added)
    (ROOT / "samples" / sid / "survivors.json").write_text(json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 150
    for sid in [a for a in sys.argv[1:] if not a.startswith("--") and not a.isdigit()]:
        r = check(sid, n)
        if r is None:
            print(f"{sid}: skipped (file-driven)")
            continue
        print(f"{sid}: survivors={len(r['diverged']) + len(r['likely_equivalent']) + len(r['reference_bugs'])} "
              f"killed_by_fuzz={len(r['diverged'])} likely_equivalent={len(r['likely_equivalent'])} "
              f"reference_bugs={len(r['reference_bugs'])} tests_added={r['tests_added']}")
