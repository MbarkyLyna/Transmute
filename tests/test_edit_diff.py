"""Differential test: cobol_rt.edit() vs real GnuCOBOL MOVE-to-edited, for many pictures and values."""
import random
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest

from backend.app.runtime.cobol_rt import accept, edit
from backend.app.verify.cobol_live import cobc_available

PICS = ["ZZ,ZZ9.99", "-ZZ,ZZ9.99", "+ZZ,ZZ9.99", "ZZ,ZZ9.99-", "ZZ,ZZ9.99+", "ZZ,ZZ9.99CR", "ZZ,ZZ9.99DB",
        "--,--9.99", "++,++9.99", "$ZZ,ZZ9.99", "$$,$$9.99", "**,**9.99", "ZZZ9", "-ZZZ9.9", "99/99/99",
        "99B99B99", "$$$,$$9.99-", "ZZ9.99", "--9.99", "-(3)9.99"]
VALUES = ["0", "0.001", "-0.001", "-0.5", "0.5", "1", "-1", "12.345", "-12.345", "99.999", "-99.999", "123.4",
          "-123.4", "1234.5", "-1234.5", "12345.678", "-12345.678", "99999.999", "0.05", "-0.05", "7", "-7",
          "100", "-100", "1000", "-1000", "10000", "-10000"]
random.seed(7)
VALUES += [f"{random.choice(['', '-'])}{random.randint(0, 99999)}.{random.randint(0, 999):03d}" for _ in range(60)]


def build():
    lines = ["       IDENTIFICATION DIVISION.", "       PROGRAM-ID. PROBE.", "       DATA DIVISION.",
             "       WORKING-STORAGE SECTION.", "       01 SRC PIC S9(5)V999."]
    for i, p in enumerate(PICS, 1):
        lines.append(f"       01 E{i} PIC {p}.")
    lines += ["       PROCEDURE DIVISION.", "           ACCEPT SRC"]
    for i in range(1, len(PICS) + 1):
        lines += [f"           MOVE SRC TO E{i}", f'           DISPLAY "[" E{i} "]"']
    lines.append("           STOP RUN.")
    return "\n".join(lines) + "\n"


@pytest.mark.skipif(not cobc_available(), reason="needs GnuCOBOL")
def test_edit_matches_gnucobol():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "p.cob").write_text(build())
        r = subprocess.run(["cobc", "-x", "-o", str(Path(d) / "p"), str(Path(d) / "p.cob")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        bad = []
        for v in VALUES:
            out = subprocess.run([str(Path(d) / "p")], input=v + "\n", capture_output=True, text=True).stdout.split("\n")
            src = accept(v, 5, 3, signed=True)
            for i, p in enumerate(PICS):
                exp = out[i][1:-1]
                got = edit(src, p)
                if exp != got:
                    bad.append((p, v, str(src), exp, got))
        assert not bad, "\n".join(f"{p!r} v={v} src={s}: cobc={e!r} ours={g!r}" for p, v, s, e, g in bad[:25]) + f"\n{len(bad)} mismatches"
