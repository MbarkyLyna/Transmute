# Transmute

Transmute is an agent that migrates legacy COBOL programs to Python and checks that the result behaves the same. It does not stop at a translation that looks right. It compiles the original COBOL with GnuCOBOL, runs both versions on the same inputs, compares every line of output, and sends any difference back to the language model for repair.

The project was built for the EY final year project topic "Developpement d'un agent de conversion Gen IA". It uses open weight language models, free tools, and an architecture with one adapter per source and target pair.

## How it works

1. Analyze. A COBOL analyzer reads fixed and free format source, expands COPY books, and finds paragraphs, PERFORM and GO TO edges, files, data items and unreachable code. A dependency graph and its communities are shown in the interface.
2. Translate. A language model, reached through any OpenAI compatible endpoint, converts the program to Python. A small runtime library, cobol_rt, reproduces COBOL behavior that Python does not have: truncation and ROUNDED, ON SIZE ERROR, edited pictures, packed decimal, binary fields, line sequential files and GO TO flow.
3. Verify. The original runs under GnuCOBOL and the translation runs in a sandboxed subprocess. Their outputs, including output files, are compared after trailing whitespace is removed.
4. Repair. The first differences, the input files and any Python traceback go back to the model, up to a configurable number of attempts.
5. Report. The report lists pass rate per attempt, iterations, tokens, cost and wall time, and per unit figures in dependency order mode.

Two translation strategies exist. Whole program mode sends the program in one request. Dependency order mode condenses the PERFORM and GO TO graph into strongly connected components, translates the units from the leaves up, shows each unit the code of what it depends on, builds the data model without the model, and sends only changed functions during repair.

## What is supported

Fixed and free format source, COPY books, GO TO, line sequential files with FILE STATUS, decimal arithmetic with truncation, ROUNDED and ON SIZE ERROR, ACCEPT truncation rules, DISPLAY of numeric fields, edited pictures with floating signs, currency, CR, DB and check protection, packed decimal, COMP and BINARY fields that truncate to their PIC, and COMP 5 and BINARY CHAR, SHORT, LONG and DOUBLE fields that wrap like two's complement integers.

Edited pictures and binary fields are verified against the real compiler by differential tests: 20 pictures with 88 values, and 12 binary field types with 50 values.

## Programs used for evaluation

Four programs are real public COBOL from Rosetta Code, included unmodified with a SOURCE file for attribution: gcd, roman_decode, factors and leap_year. They use SEARCH, REDEFINES tables, BINARY LONG, INSPECT, reference modification and intrinsic date functions.

Eight programs were written for this project, each aimed at one COBOL behavior: invoice, invoice_free, payroll, tablestats, interest, router, packed and ledger. Each has a hand written reference translation that is used only to check the tests, never as model output.

Expected outputs always come from GnuCOBOL and are stored in golden.json files, so the project also runs on machines without a COBOL compiler.

## Quick start on Windows with WSL, or on Linux

Install the system packages once:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip gnucobol git
```

Install and test:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m pytest -q tests
```

Start the interface and open http://localhost:7860:

```bash
python -m uvicorn backend.app.main:app --port 7860
```

Without a key the interface runs in mock mode, which replays canned answers for the invoice sample and is labeled in red. Use a real model for everything else.

## Using a real model

Create a key on openrouter.ai and enable "Allow free endpoints that train on request data" in the privacy settings, because free models need it. Free endpoints may log prompts, so use only non confidential code. Then edit .env:

```
LLM_MODE=openai
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=your key here
LLM_MODEL=nvidia/nemotron-3-ultra-550b-a55b:free
LLM_MAX_TOKENS=32000
LLM_TIMEOUT=600
```

Check the connection, then run a migration:

```bash
python scripts/check_llm.py
python scripts/benchmark.py --samples invoice --runs 1
```

Reasoning models spend many tokens thinking, so the token limit and timeout above matter. Network drops and rate limits are retried automatically.

## Experiments

Compare models, prompt variants and strategies, with results written to a CSV file and a Markdown table:

```bash
python scripts/benchmark.py --models "model one,model two" --samples invoice,payroll --variants full,no_runtime --runs 3 --sleep 8
python scripts/benchmark.py --samples ledger --mode modular --runs 1
```

The no_runtime variant removes cobol_rt from the prompt. The difference between the two variants measures how much of the result comes from the runtime library and how much from the model.

Measure the quality of the tests with mutation testing, and survey real code:

```bash
python scripts/mutation_test.py invoice payroll ledger
python scripts/survey.py path/to/programs --copybooks path/to/copybooks --out docs/survey.md
```

Verified translations can be exported as fine tuning data with the export_sft option of the benchmark script.

## Measured results

With the Nemotron free model in whole program mode, every sample converged with the runtime library in the prompt, with a mean first attempt pass rate of 0.78 and about 13 thousand tokens per run. Without the library the mean first attempt pass rate was 0.20 and a run used about six times more tokens. Repeat runs of invoice and ledger on a second free model converged in 6 of 6 runs, and the repair loop recovered one run that failed its first attempt. On four real public programs from Rosetta Code (gcd, roman_decode, factors and leap_year), the same model converged on all four, with a mean first attempt pass rate of 0.94 and about 9 thousand tokens per program. One of them, roman_decode, passed 9 of 12 tests on its first attempt and was repaired on the second. These are small runs on free models, so treat them as indicative.

Dependency order mode converged on invoice and router with a real model. It makes more requests than whole program mode.

A survey of the 31 programs of the AWS CardDemo application is in docs/survey_carddemo.md. It lists which COBOL constructs each program needs, which guides what to support next.

## Scope

Equivalence is established on the test inputs of each program, not proven formally. The analyzer is based on pattern matching, not a full grammar. Programs that need CICS, SQL, indexed files or calls to external modules are reported as blocked. Generated code runs in a subprocess with time and memory limits, which is not a security boundary, so keep ALLOW_CUSTOM at 0 on any public deployment.

## Project layout

backend/app/analysis holds the analyzer, the graph and the risk scan. backend/app/runtime holds cobol_rt. backend/app/adapters holds the prompts for the COBOL to Python adapter. backend/app/agent holds the translate, verify and repair loop. backend/app/verify holds the sandbox and the GnuCOBOL runner. backend/app/llm.py is the model client. frontend holds the interface. samples holds the programs, tests and golden outputs. scripts holds the benchmark, mutation test, survey and preflight tools. tests holds the automated tests.

To add another source and target pair, subclass the adapter interface in backend/app/adapters/base.py and register it. The agent loop does not change.

## Deployment

The Dockerfile builds a Docker Space for Hugging Face on port 7860. Set the model variables as secrets and keep ALLOW_CUSTOM at 0.

## Generated tests

`python scripts/gen_tests.py [ids]` derives inputs from the program's ACCEPT targets and PICs (boundaries, overflow, rounding
edges, negatives, blank/non-numeric, the literals the program compares against), runs candidates on real GnuCOBOL, drops crashes,
hangs and duplicates, and keeps a candidate only if it makes the program print an output line shape nobody else produced.
`python scripts/equivalence_check.py <ids>` then fuzzes every mutation survivor against the reference and adds any distinguishing
input as a new oracle-validated test. File-driven programs (ledger) are skipped. This is fuzzing guided by output novelty,
not symbolic execution, and it shares its value pools with the survivor fuzz, so "no divergence" is evidence, not proof.

## Sandbox

Generated code runs in a subprocess with rlimits and a PEP 578 audit-hook jail: no sockets, no process creation, no ctypes,
no file access outside its temp dir. `tests/test_sandbox.py` attacks it. It is defence in depth, not a hardened boundary:
for public deployment run the container without network egress to anything but your LLM endpoint and keep `ALLOW_CUSTOM=0`.

## Test-suite quality (mutation testing)

`python scripts/mutation_test.py <ids>` applies one small fault at a time (drop ROUNDED, drop ON SIZE ERROR, flip `>`, change digit
counts, bypass `store()`/`accept()`) to each sample's hand-written `reference.py` and checks that a test fails.
Raw scores: invoice 86%, invoice_free 86%, payroll 71%, tablestats 57%, interest 89%, router 90%, packed 100%, ledger 61%.
Every survivor was reviewed by hand and then fuzzed (`scripts/equivalence_check.py`, results in `samples/*/survivors.json`). All remaining ones behave as equivalent mutants (storing an already two-decimal value with a third decimal,
a PIC wider than any reachable value, slicing a record wider than needed). Real gaps found and closed by adding tests include
`net == 0`, a deposit after a negative balance, 100+ records, and large fees and discounts. Results: `samples/<id>/mutation.json`.

## Attribution

Rosetta Code programs are available under the GNU Free Documentation License 1.2. Their origin is recorded in the SOURCE file of each sample.
