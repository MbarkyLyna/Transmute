import ast
import re

from ..analysis.cobol import analyze_cobol, expand_copybooks
from ..analysis.graph import summary_text, to_cytoscape, translation_units
from ..config import settings
from ..verify.sandbox import run_test
from .base import Adapter

CORE = """You are a COBOL to Python migration engine. Output ONE Python module in a ```python block, no prose.
Rules:
- The program reads stdin and writes stdout exactly like the COBOL program (ACCEPT = one stdin line each, DISPLAY = print).
- Define main() and end with: if __name__ == "__main__": main()
- Mirror the COBOL structure: one Python function per reachable paragraph, same order of execution.
- Do NOT translate unreachable paragraphs.
- NEVER use float. Use decimal.Decimal; build Decimals from strings (D("0.19")), never from float literals.
- Fields with VALUE start with that value; all others start at zero/spaces. EVALUATE/IF/PERFORM UNTIL/VARYING map to Python control flow.
- DISPLAY of several items concatenates them with no separator.
- COBOL behaviours that differ from Python and must be reproduced exactly: truncation vs ROUNDED (half away from zero),
  ON SIZE ERROR (target unchanged) vs silent high-order truncation, ACCEPT truncating input to the field byte length
  (digits only, '.' and sign not counted), DISPLAY of numerics (zero padded, '.' shown, +/- if signed),
  numeric-edited MOVE (zero suppression, floating signs, CR/DB), LINE SEQUENTIAL file semantics.
"""

RUNTIME = """- Use the helper module `cobol_rt` (already importable) for ALL of those behaviours:
    from cobol_rt import D, store, move, accept, accept_str, read_line, display_num, edit, SizeError, comp3, field_num, SeqFile, StopRun, run_flow, wrap_binary, display_binary, comp_bytes
    store(value, ints, decs, rounded=False, size_error=False, signed=False) -> Decimal as stored in PIC [S]9(ints)V9(decs)
        (truncates unless rounded=True; size_error=True raises SizeError and the target must stay unchanged;
         otherwise overflow silently keeps low-order digits; unsigned fields keep the absolute value)
    move(value, ints, decs, signed=False) -> Decimal: MOVE numeric TO numeric field (truncating; keeps a negative zero, unlike store())
    accept(line, ints, decs, signed=False) -> Decimal: ACCEPT of one stdin line into a numeric field
    accept_str(line, n) -> str: ACCEPT into PIC X(n)
    read_line() -> str: next stdin line, '' at end of input. ALWAYS get ACCEPT input with read_line(), NEVER input()
        (input() crashes when lines are missing; COBOL just leaves the field at zero/spaces). Example: WS.QTY = accept(read_line(), 4, 0)
    display_num(value, ints, decs, signed=False) -> str: DISPLAY of a numeric field
    edit(value, pic) -> str: MOVE numeric to a numeric-edited field, e.g. edit(x, "ZZ,ZZ9.99") (all signs, $, *, CR/DB supported).
        Copy the picture EXACTLY from the PIC of the receiving field in the COBOL source: never add, remove or change a sign or symbol
    Binary fields (usage in the ANALYSIS): usage=comp (COMP, COMP-4, BINARY with a PIC) behaves like DISPLAY: use store()/move()/display_num().
        usage=comp-5 (COMP-5, BINARY-CHAR/SHORT/LONG/DOUBLE): the PIC is ignored; assign with wrap_binary(value, ints, decs, signed, nbytes) using bytes= from the ANALYSIS (two's
        complement wrap) and show with display_binary(value, ints, decs, signed, nbytes). comp_bytes(value, ints, decs, signed, native) gives stored bytes.
    comp3(value, ints, decs, signed=True) -> bytes: stored bytes of a COMP-3 field (arithmetic on COMP-3 is identical to DISPLAY)
    field_num(text, decs) -> Decimal: numeric DISPLAY field sliced from a record string (implied decimal point)
    SeqFile(name, mode) mode 'input'|'output'|'extend'; .status is the FILE STATUS ('00','10' end,'35' missing);
        .read(n) -> record padded to n chars or None at end; .write(record_str); .close(). Use the exact ASSIGN file name.
        Records are fixed-width strings: slice them by the PIC widths and rebuild them by concatenating padded fields.
    GO TO programs: make each paragraph a function returning the NAME of the paragraph to jump to (or None to fall through)
        and run them with run_flow([(name, fn), ...in source order...]); raise StopRun for STOP RUN.
- Every COMPUTE/ADD/SUBTRACT result is stored with store() using the TARGET field's ints/decs and ROUNDED/ON SIZE ERROR as written.
"""

NO_RUNTIME = "- Use only the Python standard library (decimal, sys). There is no helper module.\n"


MODULAR_RULES = """You translate ONE UNIT (one or more COBOL paragraphs) of a larger program into Python functions.
- Global state is the dict `w`, keyed by the exact COBOL data name, e.g. w["WS-GROSS"]. Numeric fields hold Decimal, alphanumeric
  fields hold str padded to the PIC width, tables are lists (COBOL index i is list index i-1). `w` is already declared: never redeclare it.
- Define exactly one function per paragraph of this unit, named p_<PARAGRAPH-NAME with every '-' replaced by '_'>, no arguments.
- PERFORM X -> call p_X(). PERFORM X THRU Y -> call each paragraph from X to Y in source order. PERFORM X UNTIL c -> while not (c): p_X().
- GO TO X -> `return "X"` (the paragraph NAME, as a string). A paragraph that does not jump returns None (execution falls through).
- STOP RUN / GOBACK -> raise StopRun.
- Code of the units this one depends on is shown for reference. Call those functions; never redefine them.
- Imports are already present (sys, Decimal, cobol_rt names). Output only the functions, in one ```python block, no prose."""

DATA_NOTE = "Data items are listed in the ANALYSIS (name, PIC, ints/decs, usage). OCCURS tables are lists of that length."


def fn_name(paragraph: str) -> str:
    return "p_" + re.sub(r"[^A-Za-z0-9]", "_", paragraph)



NO_RUNTIME_IO = """
- Read stdin with sys.stdin.readline() (it returns '' at end of input); NEVER input(): COBOL leaves an ACCEPT target at zero/spaces when no line is left.
"""

class CobolToPython(Adapter):
    name = "cobol->python"
    source_lang = "COBOL"
    target_lang = "Python"
    variant: str | None = None  # full | no_runtime (ablation); defaults to PROMPT_VARIANT

    def system_prompt(self) -> str:
        return CORE + ((NO_RUNTIME + NO_RUNTIME_IO) if (self.variant or settings.prompt_variant) == "no_runtime" else RUNTIME)

    def analyze(self, source: str, copybooks: dict | None = None):
        return analyze_cobol(source, copybooks)

    def graph_json(self, analysis) -> dict:
        return to_cytoscape(analysis)

    def initial_messages(self, source, analysis, copybooks=None):
        expanded, _, _ = expand_copybooks(source, copybooks or {})
        user = f"ANALYSIS\n{summary_text(analysis)}\n\nCOBOL SOURCE (COPY books expanded)\n{expanded}\n\nTranslate it."
        return [{"role": "system", "content": self.system_prompt()}, {"role": "user", "content": user}]

    def repair_message(self, feedback: str):
        return {"role": "user", "content": f"Your translation is not equivalent to the COBOL program.\n{feedback}\n"
                "Fix the cause (not the symptom). Return the complete corrected module in one ```python block."}

    def extract_code(self, llm_text: str) -> str:
        blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", llm_text, re.S)
        return (max(blocks, key=len) if blocks else llm_text).strip() + "\n"

    # ---- modular (dependency-ordered) translation -------------------------------------------------------
    supports_modular = True

    def units(self, analysis):
        return translation_units(analysis)

    def data_preamble(self, analysis) -> str:
        """Deterministic data model: no LLM involved. One entry per elementary item, keyed by COBOL name."""
        lines, seen = [], set()
        for it in analysis.data_items:
            if not it.pic or it.name in seen or it.name == "FILLER":
                continue
            seen.add(it.name)
            width = max(it.ints, 1)
            val = (it.value or "").strip().strip(".")
            if it.kind in ("numeric",):
                num = re.fullmatch(r"[+-]?\d+(\.\d+)?", val)
                init = f'D("{val}")' if num else 'D("0")'
            else:
                width = len(_expand_pic(it.pic)) if it.kind == "edited" else width
                lit = re.fullmatch(r"[\"'](.*)[\"']", val)
                init = f"{lit.group(1)!r}.ljust({width})" if lit else f"{' ' * width!r}"
            if it.occurs:
                init = f"[{init} for _ in range({it.occurs})]"
            lines.append(f'    "{it.name}": {init},')
        return "w = {\n" + "\n".join(lines) + "\n}\n"

    def unit_messages(self, source, analysis, unit, translated: dict, copybooks=None):
        by = {p.name: p for p in analysis.paragraphs}
        cobol = "\n".join(line for n in unit["paragraphs"] for line in by[n].src)
        deps = "\n\n".join(translated[fn_name(d)] for d in unit["depends_on"] if fn_name(d) in translated) or "(none)"
        user = (f"ANALYSIS\n{summary_text(analysis)}\n\n{DATA_NOTE}\n\nUNIT PARAGRAPHS: {', '.join(unit['paragraphs'])}\n"
                f"UNIT DEPENDS ON: {', '.join(unit['depends_on']) or 'nothing'}\n\nCOBOL OF THIS UNIT\n{cobol}\n\n"
                f"ALREADY TRANSLATED DEPENDENCIES\n{deps}\n\nTranslate this unit.")
        return [{"role": "system", "content": self.system_prompt().split("Rules:")[0] + "\n" + MODULAR_RULES + "\n" + self.system_prompt().split("Rules:", 1)[1]},
                {"role": "user", "content": user}]

    def extract_functions(self, text: str) -> dict:
        """{function name: source} for every top-level p_* function in the answer; unparsable code yields {}."""
        funcs = {}
        for block in (re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S) or [text]):
            try:
                tree = ast.parse(block)
            except SyntaxError:
                continue
            for node in tree.body:
                if isinstance(node, ast.FunctionDef) and node.name.startswith("p_"):
                    funcs[node.name] = ast.get_source_segment(block, node)
        return funcs

    def assemble(self, analysis, funcs: dict) -> str:
        names = [p.name for p in analysis.paragraphs if p.name in analysis.reachable]
        header = ("import sys\nfrom decimal import Decimal\nfrom cobol_rt import (D, store, move, accept, accept_str, display_num, edit,"
                  " SizeError, comp3, field_num, SeqFile, StopRun, run_flow)\n\n")
        body = "\n\n".join(funcs[fn_name(n)] for n in names if fn_name(n) in funcs)
        flow = ",\n              ".join(f'("{n}", {fn_name(n)})' for n in names if fn_name(n) in funcs)
        return (header + self.data_preamble(analysis) + "\n\n" + body + f"\n\n\ndef main():\n    run_flow([{flow}])\n\n\n"
                'if __name__ == "__main__":\n    main()\n')

    def repair_modular_message(self, source, analysis, funcs: dict, feedback: str, copybooks=None):
        expanded, _, _ = expand_copybooks(source, copybooks or {})
        cur = "\n\n".join(funcs.values())
        return {"role": "user", "content": f"The assembled program is not equivalent to the COBOL original.\n{feedback}\n\n"
                f"COBOL SOURCE\n{expanded}\n\nCURRENT PYTHON FUNCTIONS\n{cur}\n\nReturn ONLY the functions that must change, "
                "complete and with the same names, in one ```python block."}

    def run_target(self, code, test, timeout):
        return run_test(code, test, timeout)


ADAPTERS = {a.name: a for a in (CobolToPython(),)}


def _expand_pic(pic: str) -> str:
    return re.sub(r"(.)\((\d+)\)", lambda m: m.group(1) * int(m.group(2)), pic.upper())
