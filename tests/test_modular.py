"""Graph-driven (modular) translation: order, units, assembly, and the full loop with the canned mock."""
from backend.app.adapters.cobol_python import ADAPTERS, fn_name
from backend.app.agent.loop import migrate
from backend.app.llm import LLMResult, MockClient
from backend.app.samples import list_samples, load_sample

AD = ADAPTERS["cobol->python"]


def units(sid):
    s = load_sample(sid)
    return AD.units(AD.analyze(s["source"], s["copybooks"]))


def test_order_is_callees_first_and_skips_unreachable():
    us = units("invoice")
    flat = [p for u in us for p in u["paragraphs"]]
    assert "LEGACY-REPORT" not in flat
    assert flat.index("FAIL-OVERFLOW") < flat.index("COMPUTE-AMOUNTS") < flat.index("MAIN-PARA") == len(flat) - 1
    for i, u in enumerate(us):  # every dependency is translated in an earlier unit
        earlier = {p for v in us[:i] for p in v["paragraphs"]}
        assert set(u["depends_on"]) <= earlier


def test_go_to_cycle_is_one_unit():
    big = [u for u in units("router") if len(u["paragraphs"]) > 1]
    assert len(big) == 1 and {"READ-LOOP", "DO-ADD", "SHOW-TOTAL"} <= set(big[0]["paragraphs"])


def test_every_sample_has_valid_order_and_a_data_model_that_executes():
    import decimal
    for smp in list_samples():
        s = load_sample(smp["id"])
        a = AD.analyze(s["source"], s["copybooks"])
        us = AD.units(a)
        assert sorted(p for u in us for p in u["paragraphs"]) == sorted(a.reachable)
        for i, u in enumerate(us):
            assert set(u["depends_on"]) <= {p for v in us[:i] for p in v["paragraphs"]}
        ns = {"D": decimal.Decimal}
        exec(AD.data_preamble(a), ns)
        assert all(it.name in ns["w"] for it in a.data_items if it.pic and it.name != "FILLER")


def test_modular_loop_with_mock_repairs_and_converges():
    s = load_sample("invoice")
    seen = []

    class Spy(MockClient):
        def chat(self, messages):
            seen.append(messages[-1]["content"])
            return super().chat(messages)

    ev = list(migrate(AD, s["source"], s["tests"], s["golden"], Spy(), 3, s["copybooks"], mode="modular"))
    res = [e for e in ev if e["type"] == "attempt_result"]
    assert res[0]["pass_rate"] < 1 and res[-1]["pass_rate"] == 1
    rep = ev[-1]["report"]
    assert rep["mode"] == "modular" and rep["converged"] and rep["repair"]["calls"] == 1
    assert [m["name"] for m in rep["modules"]] == ["U1", "U2", "U3", "U4", "U5"]
    flat = [p for grp in rep["translation_order"] for p in grp]
    assert flat.index("FAIL-OVERFLOW") < flat.index("COMPUTE-AMOUNTS")
    main_prompt = next(m for m in seen if "UNIT PARAGRAPHS: MAIN-PARA" in m)
    assert "def p_READ_INPUT" in main_prompt and "def p_COMPUTE_AMOUNTS" in main_prompt  # dependencies shown as context
    assert sum(m["prompt_tokens"] for m in rep["modules"]) + rep["repair"]["prompt_tokens"] == rep["prompt_tokens"]


def test_missing_function_triggers_one_retry():
    s = load_sample("tablestats")

    class Lazy:
        mock, model, calls = False, "lazy", 0

        def chat(self, messages):
            self.calls += 1
            return LLMResult("```python\ndef p_WRONG():\n    pass\n```", 1, 1, 0.0, "lazy")

    c = Lazy()
    ev = list(migrate(AD, s["source"], s["tests"], s["golden"], c, 1, s["copybooks"], mode="modular"))
    assert c.calls >= 2 * 4 and ev[-1]["report"]["conversion_rate"] == 0.0  # each of 4 units retried once, none translated
