"""Every bundled sample: analysis works, golden outputs are fresh, reference translation passes,
and the agent loop converges when the LLM returns that reference."""
import pytest

from backend.app.adapters.cobol_python import ADAPTERS
from backend.app.agent.loop import migrate
from backend.app.llm import LLMResult
from backend.app.samples import list_samples, load_sample
from backend.app.config import settings
from backend.app.verify.cobol_live import LiveReference, cobc_available
from backend.app.verify.differential import compare, normalize
from backend.app.verify.sandbox import RunResult, run_test

IDS = [s["id"] for s in list_samples()]
AD = ADAPTERS["cobol->python"]


class RefClient:
    mock, model = False, "reference-oracle"

    def __init__(self, code):
        self.code = code

    def chat(self, messages):
        return LLMResult(f"```python\n{self.code}\n```", 10, 10, 0.0, self.model)


def test_samples_present():
    assert {"invoice", "payroll", "tablestats", "interest"} <= set(IDS)


@pytest.mark.parametrize("sid", IDS)
def test_reference_passes_golden(sid):
    s = load_sample(sid)
    ref = settings.samples_dir / sid / "reference.py"
    if not ref.exists():
        pytest.skip("real public program: no hand-written reference translation")
    code = ref.read_text()
    for t in s["tests"]:
        r = compare(t, RunResult(s["golden"][t["name"]], "", 0), run_test(code, t, 5))
        assert r.passed, f"{sid}/{t['name']}\n{r.diff}\n{r.error}"


@pytest.mark.parametrize("sid", IDS)
def test_loop_converges_with_reference(sid):
    s = load_sample(sid)
    ref = settings.samples_dir / sid / "reference.py"
    if not ref.exists():
        pytest.skip("real public program: no hand-written reference translation")
    code = ref.read_text()
    ev = list(migrate(AD, s["source"], s["tests"], s["golden"], RefClient(code), 2, s["copybooks"]))
    assert ev[-1]["type"] == "done" and ev[-1]["report"]["converged"]


@pytest.mark.parametrize("sid", IDS)
def test_analysis(sid):
    smp = load_sample(sid)
    a = AD.analyze(smp["source"], smp["copybooks"])
    assert a.paragraphs and a.data_items
    assert a.unreachable in ([], ["LEGACY-REPORT"], ["AUDIT-PARA"], ["DEAD-PARA"])
    assert a.paragraphs


@pytest.mark.skipif(not cobc_available(), reason="needs GnuCOBOL")
@pytest.mark.parametrize("sid", IDS)
def test_golden_is_fresh(sid):
    s = load_sample(sid)
    ref = LiveReference(s["source"], s["copybooks"])
    try:
        for t in s["tests"]:
            assert normalize(ref.run(t).stdout) == s["golden"][t["name"]], f"stale golden {sid}/{t['name']}"
    finally:
        ref.close()
