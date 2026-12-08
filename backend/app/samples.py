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
        "tests_generated": json.loads((d / "tests_generated.json").read_text()) if (d / "tests_generated.json").exists() else [],
        "golden_generated": json.loads((d / "golden_generated.json").read_text()) if (d / "golden_generated.json").exists() else {},
    }


def with_generated(sample: dict) -> dict:
    """Hand-written tests + oracle-validated generated tests (names never collide: generated ones are gen_NNN)."""
    out = dict(sample)
    out["tests"] = sample["tests"] + sample["tests_generated"]
    out["golden"] = {**(sample["golden"] or {}), **sample["golden_generated"]} if sample["golden"] is not None else None
    return out
