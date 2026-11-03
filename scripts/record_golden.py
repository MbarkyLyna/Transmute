"""Record GnuCOBOL outputs so golden mode works on machines without cobc (e.g. the HF Space).
Usage: python scripts/record_golden.py invoice
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.samples import load_sample  # noqa: E402
from backend.app.verify.cobol_live import LiveReference, cobc_available  # noqa: E402
from backend.app.verify.differential import normalize  # noqa: E402

sid = sys.argv[1] if len(sys.argv) > 1 else "invoice"
if not cobc_available():
    sys.exit("cobc not found. Install GnuCOBOL first (sudo apt install gnucobol).")
s = load_sample(sid)
ref = LiveReference(s["source"], s["copybooks"])
golden = {t["name"]: normalize(ref.run(t).stdout) for t in s["tests"]}
ref.close()
out = Path(__file__).resolve().parents[1] / "samples" / sid / "golden.json"
out.write_text(json.dumps(golden, indent=1))
print(f"wrote {out} ({len(golden)} cases)")
