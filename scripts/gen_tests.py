"""Generate oracle-validated tests for stdin-driven samples: samples/<id>/tests_generated.json + golden_generated.json.

Every kept test was executed on real GnuCOBOL; its output is the golden value.
Usage: python scripts/gen_tests.py invoice payroll ...   (or no args = all stdin-driven samples)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.analysis.cobol import analyze_cobol  # noqa: E402
from backend.app.analysis.testgen import candidates, select  # noqa: E402
from backend.app.samples import list_samples, load_sample  # noqa: E402
from backend.app.verify.cobol_live import LiveReference, cobc_available  # noqa: E402
from backend.app.verify.differential import normalize  # noqa: E402


def generate(sid: str, cap: int = 40):
    s = load_sample(sid)
    if any("files" in t for t in s["tests"]):
        return None
    an = analyze_cobol(s["source"], s["copybooks"])
    ref = LiveReference(s["source"], s["copybooks"])
    ref.run_timeout = 0.3  # programs that wait on stdin forever are discarded quickly
    ok = []
    try:
        for stdin in candidates(an, s["source"]):
            r = ref.run({"name": "c", "stdin": stdin})
            out = normalize(r.stdout)
            if r.timed_out or r.returncode != 0 or not out.strip():
                continue
            ok.append((stdin, out))
    finally:
        ref.close()
    kept = select(ok, cap)
    tests = [{"name": f"gen_{i:03d}", "stdin": st} for i, (st, _) in enumerate(kept)]
    golden = {f"gen_{i:03d}": out for i, (_, out) in enumerate(kept)}
    return tests, golden, len(ok)


if __name__ == "__main__":
    if not cobc_available():
        sys.exit("cobc required: apt install gnucobol")
    for sid in sys.argv[1:] or [x["id"] for x in list_samples()]:
        res = generate(sid)
        if res is None:
            print(f"{sid}: skipped (file-driven)")
            continue
        tests, golden, valid = res
        d = ROOT / "samples" / sid
        (d / "tests_generated.json").write_text(json.dumps(tests, indent=1))
        (d / "golden_generated.json").write_text(json.dumps(golden, indent=1))
        print(f"{sid}: {valid} valid candidates -> {len(tests)} kept")
