"""Mutation testing of a sample's test suite.

Takes the sample's known-good reference translation (samples/<id>/reference.py), applies one small
semantic fault at a time (drop ROUNDED, drop ON SIZE ERROR, flip a comparison, change a digit count,
bypass store()/accept() ...) and checks that at least one test fails against the GnuCOBOL golden
outputs. Survivors are either weak tests or equivalent mutants: read them.

Usage: python scripts/mutation_test.py invoice [payroll ...]
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.samples import load_sample, with_generated  # noqa: E402
from backend.app.verify.differential import compare  # noqa: E402
from backend.app.verify.sandbox import RunResult, run_test  # noqa: E402

HELPERS = '''
from decimal import Decimal as _Dec
def _nostore(value, ints, decs, **k):
    return D(value)
def _noacc(line, ints, decs, signed=False):
    return D(line.strip() or "0")
'''
CMP = {"<=": "<", ">=": ">", "==": "!=", "<": "<=", ">": ">="}


def is_code(line: str) -> bool:
    s = line.strip()
    return bool(s) and not s.startswith(("#", "import", "from", "print("))


def mutants(src: str):
    lines = src.split("\n")
    out = []

    def add(i, new_line, label):
        m = lines[:i] + [new_line] + lines[i + 1:]
        out.append((f"L{i + 1} [{lines[i].strip()[:70]}]  {label}", "\n".join(m)))

    for i, l in enumerate(lines):
        if not is_code(l):
            continue
        for flag in ("rounded=True", "size_error=True", "signed=True"):
            if flag in l:
                add(i, l.replace(flag, flag.replace("True", "False")), f"{flag} -> False")
        for m in re.finditer(r" (<=|>=|==|<|>) ", l):
            add(i, l[:m.start(1)] + CMP[m.group(1)] + l[m.end(1):], f"{m.group(1)} -> {CMP[m.group(1)]}")
        for m in re.finditer(r" ([+\-*]) ", l):
            if '"' in l:
                continue
            sw = {"+": "-", "-": "+", "*": "/"}[m.group(1)]
            add(i, l[:m.start(1)] + sw + l[m.end(1):], f"{m.group(1)} -> {sw}")
        for m in re.finditer(r'D\("([\d.]+)"\)', l):
            add(i, l[:m.start()] + f'D("{float(m.group(1)) + 1}")' + l[m.end():], f"constant {m.group(1)} + 1")
        for m in re.finditer(r'(?<![\w."\[])(\d{2,})(?![\w."\]])', l):
            add(i, l[:m.start()] + str(int(m.group(1)) + 1) + l[m.end():], f"literal {m.group(1)} + 1")
        if "store(" in l or "accept(" in l:
            for m in re.finditer(r", (\d+), (\d+)(?=[,)])", l):
                ints, decs = int(m.group(1)), int(m.group(2))
                for ni, nd, lab in ((ints - 1, decs, "ints-1"), (ints, decs + 1, "decs+1"), (ints, decs - 1, "decs-1")):
                    if ni >= 0 and nd >= 0 and (ni + nd) > 0:
                        add(i, l[:m.start()] + f", {ni}, {nd}" + l[m.end():], f"digits {lab}")
            if "store(" in l:
                add(i, l.replace("store(", "_nostore("), "store() bypassed (no truncation/rounding)")
            if "accept(" in l:
                add(i, l.replace("accept(", "_noacc("), "accept() bypassed (no ACCEPT truncation)")
    return out


def killed(code, tests, golden) -> bool:
    for t in tests:
        r = compare(t, RunResult(golden[t["name"]], "", 0), run_test(code, t, 5))
        if not r.passed:
            return True
    return False


def run(sid: str, generated: bool = False) -> dict:
    s = load_sample(sid)
    if generated:
        s = with_generated(s)
    ref = (ROOT / "samples" / sid / "reference.py").read_text()
    for t in s["tests"]:
        r = compare(t, RunResult(s["golden"][t["name"]], "", 0), run_test(ref, t, 5))
        assert r.passed, f"reference.py fails its own test {t['name']}:\n{r.diff}"
    # inject helpers after the cobol_rt import line
    marker = next(l for l in ref.split("\n") if l.startswith("from cobol_rt"))
    ms = []
    for label, code in mutants(ref):
        code = code.replace(marker, marker + "\n" + HELPERS, 1)
        try:
            compile(code, "m", "exec")
            ms.append((label, code))
        except SyntaxError:
            pass
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda m: killed(m[1], s["tests"], s["golden"]), ms))
    survivors = [m[0] for m, k in zip(ms, res) if not k]
    return {"sample": sid, "suite": "hand+generated" if generated else "hand-written", "tests": len(s["tests"]), "mutants": len(ms), "killed": len(ms) - len(survivors),
            "score": round((len(ms) - len(survivors)) / max(1, len(ms)), 3), "survivors": survivors}


if __name__ == "__main__":
    gen = "--generated" in sys.argv
    for sid in [a for a in sys.argv[1:] if not a.startswith("--")] or ["invoice"]:
        r = run(sid, gen)
        name = "mutation_generated.json" if gen else "mutation.json"
        (ROOT / "samples" / sid / name).write_text(json.dumps(r, indent=1))
        print(f"{sid}: {r['killed']}/{r['mutants']} mutants killed ({r['score']:.0%}) by {r['tests']} tests")
        for sv in r["survivors"]:
            print("   SURVIVED", sv)
