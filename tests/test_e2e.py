"""End to end with the mock LLM: attempt 1 must fail, attempt 2 must converge."""
from fastapi.testclient import TestClient

from backend.app.adapters.cobol_python import ADAPTERS
from backend.app.agent.loop import migrate
from backend.app.llm import MockClient
from backend.app.main import app
from backend.app.samples import load_sample


def test_repair_loop_converges():
    s = load_sample("invoice")
    ev = list(migrate(ADAPTERS["cobol->python"], s["source"], s["tests"], s["golden"], MockClient(), 3))
    res = [e for e in ev if e["type"] == "attempt_result"]
    assert res[0]["pass_rate"] < 1 and res[-1]["pass_rate"] == 1
    done = ev[-1]
    assert done["type"] == "done" and done["report"]["verdict"] == "EQUIVALENT_ON_TESTS"
    assert done["report"]["mock"] is True


def test_api():
    c = TestClient(app)
    assert c.get("/api/health").json()["mock"] is True
    assert c.post("/api/analyze", json={"sample": "invoice"}).json()["unreachable"] == ["LEGACY-REPORT"]
    assert c.post("/api/analyze", json={"source": "x"}).status_code == 403
    r = c.post("/api/migrate", json={"sample": "invoice", "max_attempts": 3})
    assert '"verdict": "EQUIVALENT_ON_TESTS"' in r.text
