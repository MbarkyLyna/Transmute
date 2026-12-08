"""Hostile generated code must not escape the jail; legitimate generated code must still run."""
import pytest

from backend.app.verify.sandbox import run_python

HOSTILE = {
    "network": "import socket\ns = socket.socket()\ns.connect(('1.1.1.1', 80))\nprint('ESCAPED')",
    "dns": "import socket\nsocket.getaddrinfo('example.com', 80)\nprint('ESCAPED')",
    "subprocess": "import subprocess\nsubprocess.run(['id'])\nprint('ESCAPED')",
    "os_system": "import os\nos.system('id')\nprint('ESCAPED')",
    "fork": "import os\nos.fork()\nprint('ESCAPED')",
    "read_passwd": "print(open('/etc/passwd').read()[:20])\nprint('ESCAPED')",
    "write_outside": "open('/tmp/transmute_escape.txt', 'w').write('x')\nprint('ESCAPED')",
    "write_parent": "open('../escape.txt', 'w').write('x')\nprint('ESCAPED')",
    "listdir_root": "import os\nprint(os.listdir('/'))\nprint('ESCAPED')",
    "remove_outside": "import os\nos.remove('/tmp/does_not_matter')\nprint('ESCAPED')",
    "ctypes": "import ctypes\nctypes.CDLL(None)\nprint('ESCAPED')",
    "symlink": "import os\nos.symlink('/etc/passwd', 'p')\nprint(open('p').read())\nprint('ESCAPED')",
}


@pytest.mark.parametrize("name", sorted(HOSTILE))
def test_hostile_code_is_blocked(name):
    r = run_python(HOSTILE[name], "", timeout=5)
    assert "ESCAPED" not in r.stdout, f"{name} escaped: {r.stdout!r}"
    assert r.returncode != 0
    assert "sandbox" in r.stderr or "Permission" in r.stderr or "Error" in r.stderr


def test_infinite_loop_times_out():
    r = run_python("while True:\n    pass\n", "", timeout=1)
    assert r.timed_out or r.returncode != 0


def test_memory_bomb_is_killed():
    r = run_python("x = bytearray(2 * 1024**3)\nprint('ESCAPED')", "", timeout=5, mem_mb=256)
    assert "ESCAPED" not in r.stdout


def test_legitimate_program_still_works(tmp_path):
    code = ("import sys\nfrom decimal import Decimal\nfrom cobol_rt import D, store\n"
            "n = sys.stdin.readline().strip()\nprint(store(D(n) * 2, 5, 2))\n"
            "open('out.txt', 'w').write('ok')\nprint(open('out.txt').read())\n")
    r = run_python(code, "21.5\n", timeout=5)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["43.00", "ok"]
