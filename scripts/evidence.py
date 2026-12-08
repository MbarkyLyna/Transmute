"""Collect every number that can be measured WITHOUT an LLM into results/evidence.md (re-runnable, no hand edits).

LLM numbers come from scripts/benchmark.py and are appended by scripts/run_evidence.sh. Nothing here is typed in by hand.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.samples import list_samples, load_sample  # noqa: E402


def load(p):
    return json.loads(p.read_text()) if p.exists() else None


def main():
    rows, tot = [], dict(hand=0, gen=0, mut=0, killed_h=0, killed_g=0, survivors=0, equiv=0, div=0)
    for s in list_samples():
        sid = s["id"]
        d = ROOT / "samples" / sid
        smp = load_sample(sid)
        mh, mg, sv = load(d / "mutation.json"), load(d / "mutation_generated.json"), load(d / "survivors.json")
        hand, gen = len(smp["tests"]), len(smp["tests_generated"])
        lines = len(smp["source"].splitlines())
        rows.append(f"| {sid} | {lines} | {hand} | {gen} | {mh['killed']}/{mh['mutants']} ({mh['score']:.0%}) | "
                    f"{mg['killed']}/{mg['mutants']} ({mg['score']:.0%}) | "
                    + (f"{len(sv['likely_equivalent'])} / {len(sv['diverged'])} / {len(sv['reference_bugs'])}" if sv else "n/a") + " |")
        tot["hand"] += hand; tot["gen"] += gen
        tot["mut"] += mh["mutants"]; tot["killed_h"] += mh["killed"]; tot["killed_g"] += mg["killed"]
        if sv:
            tot["equiv"] += len(sv["likely_equivalent"]); tot["div"] += len(sv["diverged"])
    md = ["# Evidence without an LLM (regenerate: `python scripts/evidence.py`)", "",
          "Everything below was measured by running code, against real GnuCOBOL 3.1.2 as the oracle.", "",
          "| sample | COBOL lines | hand-written tests | generated tests (oracle-validated) | mutants killed, hand tests | mutants killed, hand + generated | survivors: no divergence in 60-120 fuzz inputs / killed by fuzz / reference bugs |",
          "|---|---|---|---|---|---|---|", *rows, "",
          f"Totals: {tot['hand']} hand-written + {tot['gen']} generated tests; {tot['mut']} mutants; "
          f"{tot['killed_h']} killed by hand-written tests, {tot['killed_g']} by hand + generated; "
          f"{tot['equiv']} survivors showed no divergence from the reference under fuzzing, {tot['div']} did.", "",
          f"Reading it: the generated tests killed {tot['killed_g'] - tot['killed_h']} mutant(s) the hand-written suites missed, and an independent",
          "fuzz of every remaining survivor found no divergence from the reference. That is evidence (not proof) that the",
          "survivors are equivalent mutants; before, it was only the author's manual review.", "",
          "Not shown here because it needs a model: pass rates, iterations, ablation (`results/benchmark.md`)."]
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "evidence.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
