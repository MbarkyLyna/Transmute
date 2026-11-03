"""Run generated Python in a subprocess: timeout, rlimits, temp dir, minimal env.

This limits accidents, it is NOT a security boundary. Keep ALLOW_CUSTOM=0 on public deployments.
"""
import resource
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

RT = Path(__file__).resolve().parents[1] / "runtime" / "cobol_rt.py"


@dataclass
class RunResult:
    stdout: str
    stderr: str
    returncode: int
    timed_out: bool = False


def _limits(timeout: float, mem_mb: int):
    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, (int(timeout) + 1, int(timeout) + 1))
        resource.setrlimit(resource.RLIMIT_AS, (mem_mb << 20, mem_mb << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    return apply


def write_files(d: str, files: dict | None):
    for name, content in (files or {}).items():
        if "/" in name or name.startswith("."):
            raise ValueError(f"unsafe test file name {name!r}")
        (Path(d) / name).write_text(content, newline="")


def collect_outputs(d: str, names: list | None) -> str:
    """Output files appended to stdout in a canonical form, so one string comparison covers files too."""
    out = ""
    for n in names or []:
        f = Path(d) / n
        out += f"\n--- FILE {n} ---\n" + (f.read_text(errors="replace") if f.exists() else "<missing>")
    return out


def run_test(code: str, test: dict, timeout: float = 5.0) -> RunResult:
    return run_python(code, test["stdin"], timeout, files=test.get("files"), outputs=test.get("outputs"))


def run_python(code: str, stdin: str, timeout: float = 5.0, mem_mb: int = 512,
               files: dict | None = None, outputs: list | None = None) -> RunResult:
    with tempfile.TemporaryDirectory(prefix="transmute_") as d:
        (Path(d) / "prog.py").write_text(code)
        write_files(d, files)
        shutil.copy(RT, Path(d) / "cobol_rt.py")
        try:
            p = subprocess.run(
                [sys.executable, "-E", "-s", "prog.py"], input=stdin, capture_output=True, text=True,
                timeout=timeout, cwd=d, env={"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                preexec_fn=_limits(timeout, mem_mb),
            )
        except subprocess.TimeoutExpired:
            return RunResult("", f"TIMEOUT after {timeout}s", -1, True)
        return RunResult(p.stdout + collect_outputs(d, outputs), p.stderr[-2000:], p.returncode)
