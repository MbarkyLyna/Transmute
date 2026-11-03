"""Compare reference vs translated outputs and build the feedback for the model."""
import difflib
from dataclasses import asdict, dataclass

from .sandbox import RunResult


def normalize(s: str) -> str:
    return "\n".join(line.rstrip() for line in s.replace("\r\n", "\n").rstrip("\n").split("\n")) if s.strip() else ""


@dataclass
class CaseResult:
    name: str
    stdin: str
    passed: bool
    expected: str
    actual: str
    diff: str
    error: str

    def to_dict(self):
        return asdict(self)


def compare(test: dict, expected: RunResult, actual: RunResult) -> CaseResult:
    e, a = normalize(expected.stdout), normalize(actual.stdout)
    err = actual.stderr.strip() if (actual.returncode != 0 or actual.timed_out) else ""
    ok = e == a and not err
    diff = "" if ok else "\n".join(difflib.unified_diff(
        e.split("\n"), a.split("\n"), "expected (GnuCOBOL)", "actual (translation)", lineterm="", n=1))
    return CaseResult(test["name"], test["stdin"], ok, e, a, diff, err)


def feedback(results: list[CaseResult], limit: int = 3, tests: dict | None = None) -> str:
    bad = [r for r in results if not r.passed][:limit]
    parts = [f"{sum(r.passed for r in results)}/{len(results)} tests pass. First failing cases:"]
    for r in bad:
        files = (tests or {}).get(r.name, {}).get("files")
        extra = f" input files={ {k: v[:300] for k, v in files.items()} }" if files else ""
        parts.append(f"--- test '{r.name}' stdin={r.stdin!r}{extra}\n{r.diff[:1200]}" + (f"\nTRACEBACK:\n{r.error[-1200:]}" if r.error else ""))
    return "\n".join(parts)
