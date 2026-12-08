"""translate -> verify -> repair. Yields events (dicts); the API streams them as SSE."""
import time
from typing import Iterator

from ..adapters.base import Adapter
from ..config import settings
from ..llm import LLMClient, LLMError
from ..verify.cobol_live import make_reference
from ..verify.differential import compare, feedback


def migrate(adapter: Adapter, source: str, tests: list[dict], golden: dict | None,
            llm: LLMClient, max_attempts: int | None = None,
            copybooks: dict | None = None, mode: str | None = None) -> Iterator[dict]:
    max_attempts = max_attempts or settings.max_attempts
    if (mode or settings.translation_mode) == "modular":
        yield from migrate_modular(adapter, source, tests, golden, llm, max_attempts, copybooks)
        return
    t_start = time.time()
    analysis = adapter.analyze(source, copybooks)
    yield {"type": "analysis", "graph": adapter.graph_json(analysis)}

    try:
        ref = make_reference(source, golden, settings.verify_mode, copybooks)
    except Exception as e:  # noqa: BLE001
        yield {"type": "error", "message": str(e)}
        return
    yield {"type": "start", "model": llm.model, "mock": llm.mock, "verify": ref.mode,
           "tests": len(tests), "max_attempts": max_attempts}

    messages = adapter.initial_messages(source, analysis, copybooks)
    attempts, code, passed_all = [], "", False
    try:
        for n in range(1, max_attempts + 1):
            yield {"type": "attempt_start", "attempt": n}
            try:
                res = llm.chat(messages)
            except LLMError as e:
                yield {"type": "error", "message": str(e)}
                return
            code = adapter.extract_code(res.text)
            yield {"type": "code", "attempt": n, "code": code}

            results = [compare(t, ref.run(t), adapter.run_target(code, t, settings.run_timeout)) for t in tests]
            passed = sum(r.passed for r in results)
            row = {"attempt": n, "passed": passed, "total": len(tests), "pass_rate": round(passed / len(tests), 3),
                   "latency_s": round(res.latency, 2), "prompt_tokens": res.prompt_tokens,
                   "completion_tokens": res.completion_tokens}
            attempts.append(row)
            yield {"type": "attempt_result", **row, "cases": [r.to_dict() for r in results]}
            if passed == len(tests):
                passed_all = True
                break
            messages += [{"role": "assistant", "content": res.text}, adapter.repair_message(feedback(results, tests={t["name"]: t for t in tests}))]
    finally:
        ref.close()

    pt = sum(a["prompt_tokens"] for a in attempts)
    ct = sum(a["completion_tokens"] for a in attempts)
    cost = pt / 1e6 * settings.price_in + ct / 1e6 * settings.price_out
    yield {"type": "done", "code": code, "report": {
        "program": analysis.program_id, "adapter": adapter.name, "model": llm.model, "mock": llm.mock,
        "verify_mode": ref.mode, "verdict": "EQUIVALENT_ON_TESTS" if passed_all else "NOT_CONVERGED",
        "converged": passed_all, "iterations": len(attempts), "attempts": attempts,
        "prompt_tokens": pt, "completion_tokens": ct, "cost_eur": round(cost, 6),
        "wall_s": round(time.time() - t_start, 2),
        "modules": [{"name": analysis.program_id, "converged": passed_all, "iterations": len(attempts), "cost_eur": round(cost, 6)}],
        "conversion_rate": 1.0 if passed_all else 0.0,
        "best_pass_rate": max((a["pass_rate"] for a in attempts), default=0.0),
        "caveat": "Equivalence is established on the test inputs only, not proven."}}


def _cost(pt: int, ct: int) -> float:
    """EUR from MEASURED token counts (provider usage fields) times the configured price. Zero for free/local models."""
    return pt / 1e6 * settings.price_in + ct / 1e6 * settings.price_out


def migrate_modular(adapter, source, tests, golden, llm, max_attempts, copybooks=None) -> Iterator[dict]:
    """Graph-driven translation: units (SCCs of the PERFORM/GO TO graph) are translated callees first, each
    with the code of its dependencies as context; the assembled program is verified as a whole and repaired."""
    t_start = time.time()
    analysis = adapter.analyze(source, copybooks)
    units = adapter.units(analysis)
    yield {"type": "analysis", "graph": adapter.graph_json(analysis)}
    yield {"type": "plan", "units": units}
    try:
        ref = make_reference(source, golden, settings.verify_mode, copybooks)
    except Exception as e:  # noqa: BLE001
        yield {"type": "error", "message": str(e)}
        return
    yield {"type": "start", "model": llm.model, "mock": llm.mock, "verify": ref.mode, "tests": len(tests),
           "max_attempts": max_attempts, "mode": "modular"}

    funcs: dict[str, str] = {}
    modules = []
    from ..adapters.cobol_python import fn_name  # local import: avoids a hard dependency of the loop on one adapter
    try:
        for u in units:
            yield {"type": "unit_start", "unit": u["id"], "paragraphs": u["paragraphs"], "wave": u["wave"]}
            msgs = adapter.unit_messages(source, analysis, u, funcs, copybooks)
            want = {fn_name(p) for p in u["paragraphs"]}
            pt = ct = calls = 0
            lat = 0.0
            got: dict[str, str] = {}
            for retry in range(2):
                try:
                    res = llm.chat(msgs)
                except LLMError as e:
                    yield {"type": "error", "message": f"unit {u['id']} {u['paragraphs']}: {e}"}
                    return
                calls, pt, ct, lat = calls + 1, pt + res.prompt_tokens, ct + res.completion_tokens, lat + res.latency
                got = adapter.extract_functions(res.text)
                missing = sorted(want - set(got))
                if not missing:
                    break
                msgs = msgs + [{"role": "assistant", "content": res.text}, {"role": "user", "content":
                               f"Missing or unparsable functions: {missing}. Return ALL functions of this unit in one ```python block."}]
            funcs.update({k: v for k, v in got.items() if k in want})
            m = {"name": u["id"], "paragraphs": u["paragraphs"], "wave": u["wave"], "community": u["community"],
                 "calls": calls, "prompt_tokens": pt, "completion_tokens": ct, "latency_s": round(lat, 2),
                 "cost_eur": round(_cost(pt, ct), 6), "translated": not (want - set(funcs))}
            modules.append(m)
            yield {"type": "unit_done", **m}

        attempts, code, passed_all, repair = [], "", False, {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
        for n in range(1, max_attempts + 1):
            yield {"type": "attempt_start", "attempt": n}
            code = adapter.assemble(analysis, funcs)
            yield {"type": "code", "attempt": n, "code": code}
            results = [compare(t, ref.run(t), adapter.run_target(code, t, settings.run_timeout)) for t in tests]
            passed = sum(r.passed for r in results)
            row = {"attempt": n, "passed": passed, "total": len(tests), "pass_rate": round(passed / len(tests), 3),
                   "latency_s": 0, "prompt_tokens": 0, "completion_tokens": 0}
            attempts.append(row)
            yield {"type": "attempt_result", **row, "cases": [r.to_dict() for r in results]}
            if passed == len(tests):
                passed_all = True
                break
            if n == max_attempts:
                break
            msg = adapter.repair_modular_message(source, analysis, funcs, feedback(results, tests={t["name"]: t for t in tests}), copybooks)
            try:
                res = llm.chat(adapter.unit_messages(source, analysis, units[-1], funcs, copybooks)[:1] + [msg])
            except LLMError as e:
                yield {"type": "error", "message": f"repair: {e}"}
                return
            repair["calls"] += 1
            repair["prompt_tokens"] += res.prompt_tokens
            repair["completion_tokens"] += res.completion_tokens
            attempts[-1].update(latency_s=round(res.latency, 2), prompt_tokens=res.prompt_tokens,
                                completion_tokens=res.completion_tokens)
            funcs.update(adapter.extract_functions(res.text))
    finally:
        ref.close()

    pt = sum(m["prompt_tokens"] for m in modules) + repair["prompt_tokens"]
    ct = sum(m["completion_tokens"] for m in modules) + repair["completion_tokens"]
    yield {"type": "done", "code": code, "report": {
        "program": analysis.program_id, "adapter": adapter.name, "model": llm.model, "mock": llm.mock, "mode": "modular",
        "verify_mode": ref.mode, "verdict": "EQUIVALENT_ON_TESTS" if passed_all else "NOT_CONVERGED",
        "converged": passed_all, "iterations": len(attempts), "attempts": attempts, "modules": modules, "repair": repair,
        "translation_order": [u["paragraphs"] for u in units],
        "prompt_tokens": pt, "completion_tokens": ct, "cost_eur": round(_cost(pt, ct), 6),
        "wall_s": round(time.time() - t_start, 2),
        # verified = the assembled program matched COBOL on every test. translated = units the model returned parsable code for.
        "conversion_rate": 1.0 if passed_all else 0.0,
        "units_translated_rate": round(sum(m["translated"] for m in modules) / max(1, len(modules)), 3),
        "units_total": len(modules),
        "best_pass_rate": max((a["pass_rate"] for a in attempts), default=0.0),
        "caveat": "Equivalence is established on the test inputs only, not proven."}}
