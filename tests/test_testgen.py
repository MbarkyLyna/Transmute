"""Generated tests: the hand-written reference translation must agree with real GnuCOBOL on every one of them,
the stored goldens must still match the oracle, and the held-out scorer must work."""
from pathlib import Path

import pytest

from backend.app.analysis.cobol import analyze_cobol
from backend.app.analysis.testgen import accept_targets, candidates, numeric_pool
from backend.app.config import settings
from backend.app.samples import list_samples, load_sample, with_generated
from backend.app.verify.cobol_live import LiveReference, cobc_available
from backend.app.verify.differential import compare, normalize
from backend.app.verify.sandbox import RunResult, run_test
from scripts.benchmark import heldout_pass

ROOT = Path(__file__).resolve().parent.parent
IDS = [s["id"] for s in list_samples()
       if not any("files" in t for t in load_sample(s["id"])["tests"])
       and (ROOT / "samples" / s["id"] / "reference.py").exists()]


def test_accept_targets_in_source_order():
    s = load_sample("invoice")
    assert accept_targets(analyze_cobol(s["source"])) == ["WS-QTY", "WS-PRICE", "WS-DISC-PCT"]


def test_numeric_pool_has_overflow_and_rounding_boundaries():
    pool = numeric_pool(3, 2, True)
    assert "999.99" in pool and "9999" in pool and "0.005" in pool and "-1" in pool and "" in pool


def test_candidates_are_deterministic():
    s = load_sample("payroll")
    an = analyze_cobol(s["source"])
    assert candidates(an, s["source"]) == candidates(an, s["source"])


@pytest.mark.parametrize("sid", IDS)
def test_generated_tests_exist_and_are_many(sid):
    s = load_sample(sid)
    assert len(s["tests_generated"]) >= 10, "run scripts/gen_tests.py"
    assert set(s["golden_generated"]) == {t["name"] for t in s["tests_generated"]}
    assert len(with_generated(s)["tests"]) > len(s["tests"])


@pytest.mark.parametrize("sid", IDS)
def test_reference_agrees_with_cobol_on_generated_tests(sid):
    s = load_sample(sid)
    code = (settings.samples_dir / sid / "reference.py").read_text()
    for t in s["tests_generated"]:
        r = compare(t, RunResult(s["golden_generated"][t["name"]], "", 0), run_test(code, t, 5))
        assert r.passed, f"{sid}/{t['name']} stdin={t['stdin']!r}\n{r.diff}\n{r.error}"


@pytest.mark.skipif(not cobc_available(), reason="needs GnuCOBOL")
@pytest.mark.parametrize("sid", IDS)
def test_generated_goldens_match_live_cobol(sid):
    s = load_sample(sid)
    ref = LiveReference(s["source"], s["copybooks"])
    try:
        for t in s["tests_generated"]:
            assert normalize(ref.run(t).stdout) == s["golden_generated"][t["name"]], t["name"]
    finally:
        ref.close()


def test_heldout_pass_scores_reference_perfect_and_bad_code_zero():
    s = load_sample("invoice")
    good = (settings.samples_dir / "invoice" / "reference.py").read_text()
    assert heldout_pass(s, good) == 1.0
    assert heldout_pass(s, "print('nope')\n") < 0.2
    assert heldout_pass(s, "") is None
