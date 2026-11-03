"""Run the analyzer over real COBOL and report what blocks translation.

Usage: python scripts/survey.py <dir-with-programs> [--copybooks <dir>] [--out docs/survey.md]
"""
import argparse
import glob
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.analysis.cobol import analyze_cobol  # noqa: E402
from backend.app.analysis.risks import verdict  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("programs")
ap.add_argument("--copybooks")
ap.add_argument("--out")
a = ap.parse_args()
cpy = {}
if a.copybooks:
    cpy = {os.path.splitext(os.path.basename(f))[0].upper(): open(f, errors="replace").read() for f in glob.glob(a.copybooks + "/*")}
files = sorted(f for f in glob.glob(a.programs + "/*") if f.lower().endswith((".cbl", ".cob", ".cobol")))
t0 = time.time()
rows, blockers = [], Counter()
for f in files:
    an = analyze_cobol(open(f, errors="replace").read(), cpy)
    v = verdict(an.risks)
    for k, r in an.risks.items():
        blockers[(k, r["severity"])] += 1
    rows.append((os.path.basename(f), an.line_count, len(an.paragraphs), len(an.data_items), len(an.unreachable),
                 len(an.missing_copybooks), v, ", ".join(k for k, r in an.risks.items() if r["severity"] != "model-handled")))
md = [f"Analyzed {len(rows)} programs in {time.time() - t0:.2f}s.\n", "| program | lines (incl. copybooks) | paragraphs | data items | unreachable | unresolved COPY | verdict | blocking constructs |", "|---|---|---|---|---|---|---|---|"]
md += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
c = Counter(r[6] for r in rows)
md += ["", "Verdicts: " + ", ".join(f"{k}={v}" for k, v in c.most_common()), "", "| construct | severity | programs using it |", "|---|---|---|"]
md += [f"| {k} | {s} | {n}/{len(rows)} |" for (k, s), n in sorted(blockers.items(), key=lambda x: (-{'blocker': 3, 'runtime-gap': 2, 'model-handled': 1}[x[0][1]], -x[1]))]
print("\n".join(md))
if a.out:
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(md) + "\n")
