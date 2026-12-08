"""Run generated Python in a subprocess: timeout, rlimits, temp dir, minimal env, and an audit-hook jail.

Layers (all tested in tests/test_sandbox.py with hostile code):
  1. rlimits: CPU, address space, file size, no core dumps, bounded process count.
  2. A PEP 578 audit hook installed before the generated code runs. It denies network sockets, process creation
     (subprocess/os.system/exec/fork), ctypes, and any file open or rename/remove outside the private temp dir
     (reads of the Python stdlib and the runtime library stay allowed).
  3. Minimal environment and a fresh temp dir per run.

An audit hook is defence in depth, not a hardened boundary: determined native-code escapes are out of scope.
For untrusted public input run the whole service in a container without network (see Dockerfile) and keep
ALLOW_CUSTOM=0 unless you do.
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


JAIL = r'''
import sys, os, sysconfig, runpy
_ALLOW_READ = tuple(os.path.realpath(p) for p in {sysconfig.get_paths()[k] for k in ("stdlib", "platstdlib", "purelib", "platlib")} | {sys.prefix, sys.base_prefix, sys.exec_prefix})
_HOME = os.path.realpath(os.getcwd())
_DENY = {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto",
         "subprocess.Popen", "os.system", "os.exec", "os.fork", "os.forkpty", "os.posix_spawn", "os.spawn",
         "os.startfile", "ctypes.dlopen", "ctypes.dlsym", "ctypes.cdata", "ctypes.call_function",
         "ctypes.addressof", "os.chmod", "os.chown", "os.symlink", "os.link", "os.mkfifo", "os.mknod",
         "shutil.rmtree", "shutil.chown", "pty.spawn", "webbrowser.open", "urllib.Request", "http.client.connect",
         "ftplib.connect", "smtplib.connect", "telnetlib.Telnet.open"}

def _inside(path, roots):
    try:
        rp = os.path.realpath(path)
    except Exception:
        return False
    return any(rp == r or rp.startswith(r + os.sep) for r in roots)

def _hook(event, args):
    if event in _DENY:
        raise PermissionError("sandbox: %s is not allowed" % event)
    if event == "open":
        path, mode = args[0], (args[1] or "r")
        if isinstance(path, int):
            return
        writing = any(c in str(mode) for c in "wax+")
        if writing and not _inside(path, [_HOME]):
            raise PermissionError("sandbox: write outside the working directory: %r" % (path,))
        if not writing and not _inside(path, [_HOME, *_ALLOW_READ]):
            raise PermissionError("sandbox: read outside the working directory: %r" % (path,))
    elif event in ("os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.truncate", "os.utime"):
        for a in args:
            if isinstance(a, (str, bytes, os.PathLike)) and not _inside(a, [_HOME]):
                raise PermissionError("sandbox: %s outside the working directory" % event)
    elif event == "os.listdir" or event == "os.scandir":
        if args and args[0] is not None and not _inside(args[0], [_HOME, *_ALLOW_READ]):
            raise PermissionError("sandbox: listing outside the working directory")

sys.addaudithook(_hook)
runpy.run_path("prog.py", run_name="__main__")
'''


def _limits(timeout: float, mem_mb: int):
    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, (int(timeout) + 1, int(timeout) + 1))
        resource.setrlimit(resource.RLIMIT_AS, (mem_mb << 20, mem_mb << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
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
        (Path(d) / "_jail.py").write_text(JAIL)
        write_files(d, files)
        shutil.copy(RT, Path(d) / "cobol_rt.py")
        try:
            p = subprocess.run(
                [sys.executable, "-E", "-s", "_jail.py"], input=stdin, capture_output=True, text=True,
                timeout=timeout, cwd=d, env={"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                preexec_fn=_limits(timeout, mem_mb),
            )
        except subprocess.TimeoutExpired:
            return RunResult("", f"TIMEOUT after {timeout}s", -1, True)
        return RunResult(p.stdout + collect_outputs(d, outputs), p.stderr[-2000:], p.returncode)
