import json

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .adapters.cobol_python import ADAPTERS
from .agent.loop import migrate
from .config import settings
from .llm import get_client
from .samples import list_samples, load_sample
from .verify.cobol_live import cobc_available

app = FastAPI(title="Transmute")
ADAPTER = ADAPTERS["cobol->python"]


class AnalyzeReq(BaseModel):
    sample: str | None = None
    source: str | None = None


class MigrateReq(AnalyzeReq):
    tests: list[dict] | None = None
    max_attempts: int | None = None
    mode: str | None = None  # whole | modular


def _resolve(req: AnalyzeReq) -> dict:
    if req.sample:
        try:
            return load_sample(req.sample)
        except KeyError:
            raise HTTPException(404, "unknown sample")
    if not settings.allow_custom:
        raise HTTPException(403, "Custom sources are disabled on this deployment (ALLOW_CUSTOM=0).")
    if not req.source:
        raise HTTPException(400, "provide 'sample' or 'source'")
    return {"source": req.source, "tests": getattr(req, "tests", None) or [], "golden": None, "copybooks": {}}


@app.get("/api/health")
def health():
    c = get_client()
    return {"llm_mode": settings.llm_mode, "model": c.model, "mock": c.mock, "cobc": cobc_available(),
            "verify_mode": settings.verify_mode, "allow_custom": settings.allow_custom,
            "max_attempts": settings.max_attempts}


@app.get("/api/samples")
def samples():
    return list_samples()


@app.get("/api/samples/{sample_id}")
def sample(sample_id: str):
    try:
        s = load_sample(sample_id)
    except KeyError:
        raise HTTPException(404, "unknown sample")
    return {"id": s["id"], "source": s["source"], "tests": s["tests"]}


@app.post("/api/analyze")
def analyze(req: AnalyzeReq):
    return ADAPTER.graph_json(ADAPTER.analyze(*(lambda r: (r["source"], r.get("copybooks")))(_resolve(req))))


@app.post("/api/migrate")
def migrate_endpoint(req: MigrateReq):
    s = _resolve(req)
    if not s["tests"]:
        raise HTTPException(400, "no tests")
    llm = get_client()

    def stream():
        try:
            for ev in migrate(ADAPTER, s["source"], s["tests"], s["golden"], llm, req.max_attempts, s.get("copybooks"), req.mode):
                yield f"data: {json.dumps(ev)}\n\n"
        except Exception as e:  # noqa: BLE001
            yield f"data: {json.dumps({'type': 'error', 'message': f'{type(e).__name__}: {e}'})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="ui")
