# Transmute: LLM-assisted legacy code migration with differential verification

> Open-weight LLMs, free and open-source tooling. Scoped from a Gen-AI code-conversion PFE topic but standalone.
> Terminology: this is a verification-guided translation loop (translate, run both, feed back differences), not an
> autonomous multi-tool agent. The loop is deliberately simple so every verdict is auditable.

## 1. The problem

Migrating a legacy platform to a new one is slow and risky because the business logic must be preserved exactly.
LLMs translate code well, but a translation that *looks* right is not a migration. The hard part is **proving equivalence**.

## 2. Clarification of the topic (to quote in the application)

L'agent analyse le code source d'une plateforme existante (graphe de dépendances, extraction de la logique métier),
le traduit vers la plateforme cible avec des LLM open source, puis vérifie automatiquement l'équivalence fonctionnelle
en exécutant les deux versions sur les mêmes jeux de tests et en comparant leurs résultats. Les écarts sont renvoyés
à l'agent pour correction. Un rapport mesure le taux de conversion réussi, le nombre d'itérations et le coût par module.
L'architecture est modulaire, avec un adaptateur par couple source/cible.

## 3. What it does

1. **Analyze**: parse the legacy program, extract data items, paragraphs and `PERFORM`/`CALL`/`COPY` edges,
   build a dependency graph, detect communities and unreachable code.
2. **Translate**: an LLM (open-weight model behind an OpenAI-compatible API) converts the program to Python,
   guided by the analysis and a small runtime library (`cobol_rt`) that reproduces COBOL decimal, rounding
   and edited-picture semantics.
3. **Verify**: run the original (GnuCOBOL) and the translation on the same test inputs, then compare outputs.
4. **Repair**: failing cases (diff, traceback) go back to the model for correction, up to N attempts.
5. **Report**: pass rate per attempt, number of iterations, latency, tokens, final verdict.

**Demo adapter:** COBOL to Python. The adapter interface is generic (`source → target`), so other pairs plug in.

## 4. Architecture

```mermaid
flowchart LR
  UI[Web UI<br/>Cytoscape + Monaco] -- POST /api/migrate (SSE) --> API[FastAPI]
  API --> AN[Analysis<br/>COBOL parser + NetworkX]
  API --> AG[Agent loop<br/>translate → verify → repair]
  AG --> LLM[LLM client<br/>OpenAI-compatible]
  AG --> VER[Verification<br/>GnuCOBOL + sandboxed Python]
  LLM -.-> M[(Open-weight model<br/>Qwen3-Coder / Qwen3.6)]
```

## 5. Stack (all free and open source)

| Layer | Choice |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, httpx, NetworkX |
| Agent | explicit state machine (steps are pure functions of a state, easy to port to LangGraph) |
| LLM access | any OpenAI-compatible endpoint: Ollama (default), llama.cpp, vLLM, OpenRouter free models. HF Inference Providers is no longer free |
| Models | open weights served locally by Ollama (default `qwen2.5-coder:7b`, free); any OpenAI-compatible endpoint works |
| Verification | GnuCOBOL (`cobc`) for ground truth, subprocess sandbox with timeout and resource limits |
| Tools protocol | optional MCP server (`mcp` SDK) exposing analyze and verify as tools |
| Frontend | no build step: Tailwind (CDN), Cytoscape.js, Monaco editor |
| Packaging | Docker; deploy as a Docker Space on Hugging Face |

## 6. Folder layout

```
transmute/
├── README.md
├── PROJECT.md
├── requirements.txt
├── .env.example
├── Dockerfile
├── backend/app/
│   ├── main.py                 FastAPI app, SSE endpoint, static files
│   ├── config.py               settings from environment
│   ├── llm.py                  OpenAI-compatible client and mock client
│   ├── samples.py              loads bundled samples
│   ├── analysis/cobol.py       lightweight COBOL analyzer
│   ├── analysis/graph.py       dependency graph, communities, JSON for UI
│   ├── adapters/base.py        adapter interface
│   ├── adapters/cobol_python.py  prompts and code extraction
│   ├── runtime/cobol_rt.py     COBOL semantics for generated Python
│   ├── verify/sandbox.py       safe execution of generated code
│   ├── verify/cobol_live.py    compile and run with GnuCOBOL
│   ├── verify/differential.py  compare outputs, build diffs
│   ├── agent/loop.py           translate → verify → repair loop
│   └── mcp_server.py           optional MCP tools
├── frontend/                   index.html, app.js
├── samples/                    program.cob, tests.json, golden outputs
├── scripts/                    record_golden.py, deploy_space.sh
└── tests/                      unit and end-to-end tests (mock LLM)
```

## 7. Verification strategy

- **Live mode:** GnuCOBOL installed, original program compiled and run on every test input.
- **Golden mode:** recorded outputs from GnuCOBOL (`scripts/record_golden.py`), used when `cobc` is absent.
- **Comparison:** exact stdout match after trailing-whitespace normalization; first diff shown to the model.
- **Metrics:** pass rate per attempt, attempts to converge, latency, token usage.

## 8. Security

Generated code is executed. The Space runs with `ALLOW_CUSTOM=0` (bundled samples only), subprocess timeouts,
memory limits, an isolated working directory and an audit-hook jail (no network, no subprocess, no file access outside the temp dir; see `tests/test_sandbox.py`). Do not enable custom sources on a public deployment
without stronger isolation.

## 9. Limitations (stated honestly)

- The COBOL analyzer is a lightweight parser for the common subset (paragraphs, `PERFORM`, `CALL`, `COPY`,
  `PIC` clauses), not a full grammar. A tree-sitter or ProLeap backend is the next step for production code.
- Equivalence is established on the test inputs, not proven formally. Tests are hand-written plus oracle-validated generated inputs (`analysis/testgen.py`).
- Mock LLM mode exists only for tests and offline UI checks, and it is labeled as such in the UI.
- Only the COBOL to Python adapter is implemented.
- Real-program coverage is still zero: all 31 CardDemo programs are blocked (CICS, VSAM, external CALL, binary COMP, REDEFINES). The next milestone is one real batch program verified end to end.
- LLM pass rates are produced by `scripts/run_evidence.sh` and are only claimed once `results/*/benchmark.md` is committed.

## 10. Deployment

Docker Space on Hugging Face (`sdk: docker`, port 7860). Check the current Spaces free-tier terms for Docker
Spaces before relying on them. LLM calls go to an external OpenAI-compatible endpoint, since the free CPU
hardware cannot run large models.
