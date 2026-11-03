"""Differential test: binary field semantics in cobol_rt vs real GnuCOBOL (MOVE, stored bytes, DISPLAY)."""
import random
import subprocess
import tempfile
from pathlib import Path

import pytest

from backend.app.runtime.cobol_rt import (comp_bytes, display_binary, display_num, store, wrap_binary, accept)
from backend.app.verify.cobol_live import cobc_available

# (cobol clause, kind, ints, decs, signed, nbytes or None = derived from digits)
FIELDS = [("PIC 9(4) COMP", "comp", 4, 0, False), ("PIC S9(4) COMP", "comp", 4, 0, True), ("PIC 9(2) COMP", "comp", 2, 0, False),
          ("PIC S9(9) COMP", "comp", 9, 0, True), ("PIC 9(9) COMP", "comp", 9, 0, False), ("PIC S9(7)V99 COMP", "comp", 7, 2, True),
          ("PIC S9(4) COMP-5", "comp5", 4, 0, True), ("PIC 9(4) COMP-5", "comp5", 4, 0, False), ("PIC S9(9) COMP-5", "comp5", 9, 0, True),
          ("USAGE BINARY-LONG", "comp5", 10, 0, True, 4), ("USAGE BINARY-SHORT UNSIGNED", "comp5", 5, 0, False, 2), ("USAGE BINARY-CHAR", "comp5", 3, 0, True, 1)]
random.seed(3)
VALUES = ["0", "1", "-1", "123", "-123", "255", "-255", "256", "999", "9999", "10000", "32767", "32768", "-32768", "65535", "65536",
          "70000", "100000", "-40000", "2147483647", "2147483648", "-2147483649", "12.7", "-12.7", "99999.99"]
VALUES += [str(random.randint(-3 * 10**9, 3 * 10**9)) for _ in range(25)]


def build():
    L = ["       IDENTIFICATION DIVISION.", "       PROGRAM-ID. PROBE.", "       DATA DIVISION.", "       WORKING-STORAGE SECTION.",
         "       01 SRC PIC S9(11)V99.", "       01 I PIC 99.", "       01 O PIC 999."]
    for n, (clause, *_r) in enumerate(FIELDS):
        sz = 8
        L += [f"       01 F{n} {clause}.", f"       01 R{n} REDEFINES F{n}.", f"          05 B{n} PIC X OCCURS 8 TIMES."]
    L += ["       PROCEDURE DIVISION.", "           ACCEPT SRC"]
    for n in range(len(FIELDS)):
        L += [f"           MOVE SRC TO F{n}", f'           DISPLAY "D{n}=[" F{n} "]"']
    L.append("           STOP RUN.")
    return "\n".join(L) + "\n"


@pytest.mark.skipif(not cobc_available(), reason="needs GnuCOBOL")
def test_binary_matches_gnucobol():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "p.cob").write_text(build())
        r = subprocess.run(["cobc", "-x", "-o", str(Path(d) / "p"), str(Path(d) / "p.cob")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        bad = []
        for v in VALUES:
            out = subprocess.run([str(Path(d) / "p")], input=v + "\n", capture_output=True, text=True).stdout.split("\n")
            src = accept(v, 11, 2, signed=True) if len(v.lstrip("-").split(".")[0]) <= 11 else None
            if src is None:
                continue
            for n, (clause, kind, ints, decs, signed, *nb) in enumerate(FIELDS):
                nb = nb[0] if nb else None
                exp = out[n][len(f"D{n}=["):-1]
                if kind == "comp":
                    got = display_num(store(src, ints, decs, signed=signed), ints, decs, signed)
                else:
                    got = display_binary(wrap_binary(src, ints, decs, signed, nb), ints, decs, signed, nb)
                if exp != got:
                    bad.append((clause, v, exp, got))
        assert not bad, "\n".join(f"{c} v={v}: cobc={e!r} ours={g!r}" for c, v, e, g in bad[:20]) + f"\n{len(bad)} mismatches"
