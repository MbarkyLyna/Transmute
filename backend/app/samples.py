import json
from .config import settings


def list_samples() -> list[dict]:
    out = []
    for d in sorted(p for p in settings.samples_dir.iterdir() if p.is_dir()):
        if (d / "program.cob").exists():
            out.append({"id": d.name, "title": d.name.upper()})
    return out


def load_sample(sample_id: str) -> dict:
    d = (settings.samples_dir / sample_id).resolve()
    if d.parent != settings.samples_dir.resolve() or not (d / "program.cob").exists():
        raise KeyError(sample_id)
    golden = d / "golden.json"
    return {
        "id": sample_id,
        "source": (d / "program.cob").read_text(),
        "tests": json.loads((d / "tests.json").read_text()),
        "golden": json.loads(golden.read_text()) if golden.exists() else None,
        "copybooks": {c.stem.upper(): c.read_text() for c in d.glob("*.cpy")},
    }
