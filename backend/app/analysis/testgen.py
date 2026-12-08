"""Automatic test-input generation for stdin-driven COBOL programs.

Hand-written tests only check what their author thought of. This module derives candidate inputs from the
program itself and keeps the ones that matter:

1. ACCEPT targets are found in source order and each gets a value pool built from its PIC clause:
   zero, one, the maximum value, maximum + 1 digit (size overflow), rounding boundaries (x.xx5, x.xx4999),
   negatives, blank, non-numeric text, over-long input. For alphanumeric targets the literals the program
   compares against (IF X = "A", WHEN "B" THRU "D") and their neighbours are added.
2. Random stdin sequences are drawn from those pools (seeded: reproducible).
3. Every candidate is run on the REAL COBOL program (the oracle). Candidates that crash, hang or print nothing
   are discarded, duplicates (same output) are discarded.
4. Selection is greedy on output diversity: a candidate is kept if it makes the program print at least one
   output line (after masking digits) that no kept test has produced, so the suite spans the behaviours the
   program can express rather than 200 near-copies of the same path.

Limits: no file-driven programs (tests with input files are skipped), and the oracle is only as broad as the
pools. This is fuzzing guided by output novelty, not symbolic execution.
"""
import random
import re

from .cobol import Analysis

ACCEPT_RE = re.compile(r"\bACCEPT\s+([A-Z0-9-]+)(?:\s*\([^)]*\))?(?!\s+FROM)", re.I)


def accept_targets(analysis: Analysis) -> list[str]:
    """ACCEPT targets in source order (FROM DATE/TIME style accepts are not stdin input and are skipped)."""
    out = []
    for p in analysis.paragraphs:
        for m in ACCEPT_RE.finditer(p.body):
            tail = p.body[m.end():m.end() + 12].upper().strip()
            if not tail.startswith("FROM"):
                out.append(m.group(1).upper())
    return out


def _literals(source: str) -> list[str]:
    lits = re.findall(r"[\"']([^\"']{1,8})[\"']", source)
    return [l for l in lits if re.fullmatch(r"[A-Za-z0-9]{1,3}", l)]


def numeric_pool(ints: int, decs: int, signed: bool) -> list[str]:
    nine = "9" * max(ints, 1)
    pool = ["0", "1", "0.5", "10", nine, nine + "9", "1" + "0" * ints]
    if decs:
        pool += [f"{nine}." + "9" * decs, "0." + "0" * (decs - 1) + "1", "0." + "0" * decs + "5",
                 "1." + "0" * decs + "5", "2." + "0" * decs + "4999", "0." + "9" * decs + "5", "7.125", "19.99", "0.15"]
        pool += ["0." + "0" * decs + "9", f"{nine}." + "9" * (decs + 2)]
    pool += ["-1", "-0", "-" + nine, "+5"] if signed else ["-5", "-1"]
    pool += ["", "  ", "ABC", "1.2.3", " 42 ", "9" * (ints + decs + 6)]
    return pool


def alnum_pool(width: int, lits: list[str]) -> list[str]:
    base = ["", " ", "A", "Z", "a", "0", "X" * width, "X" * (width + 3), "?"]
    out = base + lits + [l.lower() for l in lits]
    for l in lits:
        if len(l) == 1 and l.isalpha():
            out += [chr(ord(l) + 1), chr(max(ord(l) - 1, 32))]
    return out


def build_pools(analysis: Analysis, source: str) -> dict[str, list[str]]:
    lits = _literals(source)
    by = {i.name: i for i in analysis.data_items}
    pools = {}
    for name in set(accept_targets(analysis)):
        it = by.get(name)
        if it is None or not it.pic:
            pools[name] = alnum_pool(1, lits) + ["0", "1", "5"]
        elif it.kind == "numeric":
            pools[name] = numeric_pool(it.ints, it.decs, it.signed)
        else:
            pools[name] = alnum_pool(max(it.ints, 1), lits)
    return pools


def candidates(analysis: Analysis, source: str, n: int = 400, seed: int = 7) -> list[str]:
    seq = accept_targets(analysis)
    if not seq:
        return []
    lits = _literals(source)
    pools = build_pools(analysis, source)
    rng = random.Random(seed)
    allv = [v for p in pools.values() for v in p]
    out, seen = [], set()
    # structured: every pool value in first position with typical values after
    for v in pools[seq[0]]:
        out.append("\n".join([v] + [rng.choice(pools[t]) for t in seq[1:]]) + "\n")
    for _ in range(n):
        k = rng.randint(1, len(seq) + 8)
        lines = []
        for i in range(k):
            pool = pools[seq[min(i, len(seq) - 1)]] if rng.random() < 0.75 else allv
            lines.append(rng.choice(pool))
        if lits and rng.random() < 0.6:  # menu-style programs end on a literal command (E, Q, 9...)
            lines.append(rng.choice(lits))
        out.append("\n".join(lines) + "\n")
    uniq = []
    for c in out:
        if c not in seen:
            seen.add(c)
            uniq.append(c)
    return uniq


def _mask(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip())


def select(candidates_with_output: list[tuple[str, str]], cap: int = 40) -> list[tuple[str, str]]:
    """Greedy: keep a candidate only if it produces an output line shape not seen in the kept tests, or a new
    full output for the same shapes (up to cap). Candidates must already be oracle-validated."""
    kept, shapes, outputs = [], set(), set()
    ranked = sorted(candidates_with_output, key=lambda c: (len(c[0]), c[0]))
    for stdin, out in ranked:
        new_shapes = {_mask(l) for l in out.split("\n") if l.strip()} - shapes
        if out in outputs:
            continue
        if new_shapes or len(kept) < cap // 3:
            kept.append((stdin, out))
            shapes |= new_shapes
            outputs.add(out)
        if len(kept) >= cap:
            break
    return kept
