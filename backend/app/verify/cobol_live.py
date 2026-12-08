"""Ground truth: compile the original with GnuCOBOL and run it."""
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..analysis.cobol import detect_format
from .sandbox import RunResult, collect_outputs, write_files


def cobc_available() -> bool:
    return shutil.which("cobc") is not None


class LiveReference:
    mode = "live"
    run_timeout = 10

    def __init__(self, source: str, copybooks: dict | None = None):
        self.dir = tempfile.mkdtemp(prefix="transmute_cob_")
        build = Path(self.dir) / "build"
        build.mkdir()
        for name, text in (copybooks or {}).items():
            (build / f"{name}.cpy").write_text(text)
        src = build / "program.cob"
        src.write_text(source)
        self.exe = build / "program"
        cmd = ["cobc", "-x", "-I", str(build), "-o", str(self.exe), str(src)]
        if detect_format(source) == "free":
            cmd.insert(2, "-free")
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            raise RuntimeError("cobc failed:\n" + p.stderr[-1500:])

    def run(self, test: dict) -> RunResult:
        with tempfile.TemporaryDirectory(dir=self.dir) as wd:  # fresh cwd per test: files in, files out
            write_files(wd, test.get("files"))
            try:
                p = subprocess.run([str(self.exe)], input=test["stdin"], capture_output=True, text=True,
                                   timeout=self.run_timeout, cwd=wd)
            except subprocess.TimeoutExpired:
                return RunResult("", "reference timed out", -1, True)
            return RunResult(p.stdout + collect_outputs(wd, test.get("outputs")), p.stderr, p.returncode)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class GoldenReference:
    mode = "golden"

    def __init__(self, golden: dict):
        self.golden = golden

    def run(self, test: dict) -> RunResult:
        return RunResult(self.golden[test["name"]], "", 0)

    def close(self):
        pass


def make_reference(source: str, golden: dict | None, mode: str, copybooks: dict | None = None):
    if mode in ("auto", "live") and cobc_available():
        return LiveReference(source, copybooks)
    if mode == "live":
        raise RuntimeError("VERIFY_MODE=live but cobc is not installed")
    if golden is None:
        raise RuntimeError("No cobc and no golden outputs: run scripts/record_golden.py or install gnucobol")
    return GoldenReference(golden)
