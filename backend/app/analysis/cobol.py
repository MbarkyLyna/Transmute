"""Lightweight COBOL analyzer: fixed and free format, COPY expansion, GO TO, files, USAGE.
Not a full grammar (see README limitations)."""
import re
from dataclasses import dataclass, field

from .risks import find_risks

VERBS = ("COMPUTE|MOVE|DISPLAY|PERFORM|IF|ELSE|EVALUATE|ACCEPT|ADD|SUBTRACT|MULTIPLY|DIVIDE|"
         "STOP|GOBACK|CALL|EXIT|GO|READ|WRITE|OPEN|CLOSE|INITIALIZE|STRING|UNSTRING|INSPECT")
RULE_VERBS = {"COMPUTE", "IF", "EVALUATE", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"}
TERMINATOR = r"(?:STOP\s+RUN|GOBACK|EXIT\s+PROGRAM|EXEC\s+CICS\s+(?:RETURN|XCTL)\b(?:(?!END-EXEC).)*END-EXEC)"
GOTO = r"GO\s+TO\s+[A-Z0-9-]+"
_BLOCKS = [("IF", "END-IF"), ("EVALUATE", "END-EVALUATE"), ("READ", "END-READ"), ("COMPUTE", "END-COMPUTE"),
           ("ADD", "END-ADD"), ("SUBTRACT", "END-SUBTRACT"), ("PERFORM", "END-PERFORM")]
_CONDITIONAL = re.compile(r"\b(IF|ELSE|WHEN|AT\s+END|NOT\s+AT\s+END|ON\s+SIZE\s+ERROR|INVALID\s+KEY|ON\s+EXCEPTION)\b")


def unconditional_tail(body: str, stmt_pattern: str) -> bool:
    """True if the paragraph's LAST sentence ends with the statement and that statement is not inside an
    IF / ELSE / WHEN / AT END / ON SIZE ERROR clause (closed END-xxx blocks are ignored)."""
    sentences = [x for x in re.split(r"\.(?:\s|$)", body.strip()) if x.strip()]
    if not sentences:
        return False
    sent = sentences[-1]
    for _ in range(10):
        new = sent
        for a, b in _BLOCKS:
            new = re.sub(rf"\b{a}\b(?:(?!\b{a}\b|\b{b}\b).)*?\b{b}\b", " ", new)
        if new == sent:
            break
        sent = new
    return bool(re.search(stmt_pattern + r"\s*$", sent.strip())) and not _CONDITIONAL.search(sent)
ONE_WORD_STATEMENTS = {"EXIT", "CONTINUE", "GOBACK"}


@dataclass
class DataItem:
    level: int
    name: str
    pic: str | None = None
    value: str | None = None
    kind: str = "group"  # numeric | edited | alnum | group
    ints: int = 0
    decs: int = 0
    signed: bool = False
    usage: str = "display"  # display | comp-3 | binary
    owner_fd: str | None = None
    occurs: int = 0
    nbytes: int = 0  # storage bytes of binary fields (usage comp / comp-5)


@dataclass
class FileDef:
    name: str
    path: str
    status_var: str | None = None
    organization: str = "SEQUENTIAL"


@dataclass
class Paragraph:
    name: str
    line: int
    body: str = ""
    src: list[str] = field(default_factory=list)
    performs: list[str] = field(default_factory=list)
    gotos: list[str] = field(default_factory=list)
    calls: list[str] = field(default_factory=list)
    copies: list[str] = field(default_factory=list)
    uses: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    terminates: bool = False
    ends_with_goto: bool = False
    rules: list[str] = field(default_factory=list)


@dataclass
class Analysis:
    program_id: str
    data_items: list[DataItem]
    paragraphs: list[Paragraph]
    copies: list[str]
    reachable: set[str]
    files: list[FileDef] = field(default_factory=list)
    source_format: str = "fixed"
    expanded_copybooks: list[str] = field(default_factory=list)
    missing_copybooks: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    risks: dict = field(default_factory=dict)
    line_count: int = 0

    @property
    def unreachable(self) -> list[str]:
        return [p.name for p in self.paragraphs if p.name not in self.reachable]


def _expand(pic: str) -> str:
    return re.sub(r"(.)\((\d+)\)", lambda m: m.group(1) * int(m.group(2)), pic.upper())


def parse_pic(pic: str) -> dict:
    p = _expand(pic)
    if re.fullmatch(r"S?9*(V9*)?", p) and "9" in p:
        body = p.lstrip("S")
        i, _, d = body.partition("V")
        return {"kind": "numeric", "ints": len(i), "decs": len(d), "signed": p.startswith("S")}
    if re.fullmatch(r"[Z9*,B/0.+\-$]+(CR|DB)?", p) and re.search(r"[Z9*]", p):
        core = re.sub(r"(CR|DB)$", "", p)
        head, _, tail = core.partition(".")
        cnt = lambda t: sum(c in "Z9*" for c in t) + max(0, len(re.match(r"[+\-$]*", t).group(0)) - 1)  # noqa: E731
        return {"kind": "edited", "ints": cnt(head), "decs": sum(c in "Z9*" for c in tail), "signed": False}
    return {"kind": "alnum", "ints": len(p), "decs": 0, "signed": False}


def detect_format(source: str) -> str:
    if re.search(r">>\s*SOURCE\s+(FORMAT\s+(IS\s+)?)?FREE", source, re.I) or "*>" in source:
        return "free"
    lines = [l for l in source.splitlines() if l.strip()]
    odd = sum(1 for l in lines if l[:6].strip() and not l[:6].strip().isdigit())
    bad_indicator = sum(1 for l in lines if len(l) > 6 and l[6] not in " *-/DdSs\t")  # a letter in column 7
    return "free" if lines and (odd / len(lines) > 0.5 or bad_indicator >= 3 or bad_indicator / len(lines) > 0.3) else "fixed"


def expand_copybooks(source: str, copybooks: dict[str, str]) -> tuple[str, list[str], list[str]]:
    used, missing, out = [], [], []
    for line in source.splitlines():
        m = re.match(r"^\s*(?:\d{6})?\s*COPY\s+([A-Za-z0-9-]+)\s*\.\s*$", line)
        if m and m.group(1).upper() in {k.upper() for k in copybooks}:
            key = next(k for k in copybooks if k.upper() == m.group(1).upper())
            used.append(m.group(1).upper())
            out.extend(copybooks[key].splitlines())
        else:
            if m:
                missing.append(m.group(1).upper())
            out.append(line)
    return "\n".join(out) + "\n", used, missing


def _clean_lines(source: str, free: bool):
    for n, raw in enumerate(source.splitlines(), 1):
        if free:
            t = raw.split("*>")[0].rstrip()
            if t.strip() and not t.lstrip().startswith(">>"):
                yield n, t
        elif len(raw) >= 8 and raw[6] not in "*/":
            yield n, raw[7:72].rstrip()


def _is_paragraph(t: str, free: bool):
    m = re.fullmatch(r"([A-Z0-9][A-Z0-9-]*)(\s+SECTION)?\.", t.strip(), re.I)
    if not m:
        return None
    name = m.group(1).upper()
    if free and (name in ONE_WORD_STATEMENTS or name.startswith("END-")):
        return None
    if not free and t[0] == " ":
        return None
    return name


def analyze_cobol(source: str, copybooks: dict[str, str] | None = None) -> Analysis:
    source, used, missing = expand_copybooks(source, copybooks or {})
    fmt = detect_format(source)
    free = fmt == "free"
    lines = list(_clean_lines(source, free))
    proc_idx = next((i for i, (_, t) in enumerate(lines) if re.match(r"\s*PROCEDURE\s+DIVISION", t, re.I)), len(lines))
    program_id, items, copies, files, fd = "UNKNOWN", [], [], [], None

    buf = ""
    for _, t in lines[:proc_idx]:
        buf = (buf + " " + t.strip()).strip()
        if not buf.endswith("."):
            continue
        stmt, buf = buf[:-1].strip(), ""
        up = stmt.upper()
        if m := re.match(r"PROGRAM-ID\.?\s+([A-Z0-9-]+)", up):
            program_id = m.group(1)
        elif m := re.match(r"COPY\s+([A-Z0-9-]+)", up):
            copies.append(m.group(1))
        elif m := re.match(r"SELECT\s+([A-Z0-9-]+)\s+ASSIGN\s+(?:TO\s+)?[\"']?([^\"'\s]+)[\"']?(.*)", up):
            st = re.search(r"FILE\s+STATUS\s+(?:IS\s+)?([A-Z0-9-]+)", m.group(3))
            org = re.search(r"ORGANIZATION\s+(?:IS\s+)?([A-Z ]+?)(?:\s+(?:ACCESS|FILE|RECORD)|$)", m.group(3))
            files.append(FileDef(m.group(1), m.group(2), st.group(1) if st else None, org.group(1).strip() if org else "SEQUENTIAL"))
        elif m := re.match(r"FD\s+([A-Z0-9-]+)", up):
            fd = m.group(1)
        elif up.endswith("SECTION") and not up.startswith("FILE"):
            fd = None
        elif m := re.match(r"(\d{1,2})\s+([A-Z0-9-]+)(.*)$", up):
            rest = m.group(3)
            pic = re.search(r"PIC(?:TURE)?\s+(?:IS\s+)?(\S+)", rest)
            val = re.search(r"VALUE\s+(?:IS\s+)?(.+)$", rest)
            usage = "display"
            if re.search(r"\b(COMP-3|COMPUTATIONAL-3|PACKED-DECIMAL)\b", rest):
                usage = "comp-3"
            elif re.search(r"\b(COMP-5|COMPUTATIONAL-5|BINARY-CHAR|BINARY-SHORT|BINARY-LONG|BINARY-DOUBLE)\b", rest):
                usage = "comp-5"  # PIC ignored, wraps like a two's complement integer
            elif re.search(r"\b(COMP|COMP-4|COMPUTATIONAL|COMPUTATIONAL-4|BINARY)\b", rest):
                usage = "comp"  # PIC digits truncate like DISPLAY; stored binary
            occ = re.search(r"\bOCCURS\s+(\d+)", rest)
            it = DataItem(int(m.group(1)), m.group(2), pic.group(1) if pic else None, val.group(1) if val else None,
                          usage=usage, owner_fd=fd, occurs=int(occ.group(1)) if occ else 0)
            if not it.pic and (bt := re.search(r"\bBINARY-(CHAR|SHORT|LONG|DOUBLE)\b", rest)):
                digits = {"CHAR": 3, "SHORT": 5, "LONG": 10, "DOUBLE": 19}[bt.group(1)]
                it.nbytes = {"CHAR": 1, "SHORT": 2, "LONG": 4, "DOUBLE": 8}[bt.group(1)]
                it.pic = f"9({digits})" if re.search(r"\bUNSIGNED\b", rest) else f"S9({digits})"
            if it.pic:
                for k, v in parse_pic(it.pic).items():
                    setattr(it, k, v)
                if it.usage in ("comp", "comp-5") and not it.nbytes:
                    d = it.ints + it.decs
                    it.nbytes = 1 if d <= 2 else 2 if d <= 4 else 4 if d <= 9 else 8
            items.append(it)

    paras: list[Paragraph] = []
    for n, t in lines[proc_idx + 1:]:
        if re.match(r"\s*END\s+PROGRAM\b", t, re.I):
            continue
        if name := _is_paragraph(t, free):
            paras.append(Paragraph(name, n, src=[t.rstrip()]))
        elif t.strip() in ("", "."):
            if paras:
                paras[-1].body += " " + t.strip()
                paras[-1].src.append(t.rstrip())
        else:
            if not paras:  # statements directly under PROCEDURE DIVISION: implicit main paragraph
                paras.append(Paragraph("MAIN-IMPLICIT", n, src=[]))
            paras[-1].body += " " + t.strip()
            paras[-1].src.append(t.rstrip())

    for k, g in enumerate(items):  # OCCURS on a group item applies to every elementary item below it
        if g.occurs and not g.pic:
            for c in items[k + 1:]:
                if c.level <= g.level:
                    break
                c.occurs = max(c.occurs, g.occurs)
    names = {p.name for p in paras}
    data_names = {i.name for i in items if i.pic or i.level in (1, 77)}
    owner = {i.name: i.owner_fd for i in items if i.owner_fd}
    file_names = {f.name for f in files}
    order = [x.name for x in paras]
    for p in paras:
        body = re.sub(r'"[^"]*"|\'[^\']*\'', '""', p.body.upper())
        for m in re.finditer(r"PERFORM\s+([A-Z0-9-]+)(?:\s+(?:THRU|THROUGH)\s+([A-Z0-9-]+))?", body):
            if m.group(1) in names:
                p.performs.append(m.group(1))
                if m.group(2) in names:
                    a, b = order.index(m.group(1)), order.index(m.group(2))
                    p.performs += order[a + 1:b + 1]
        p.gotos = [g for g in re.findall(r"GO\s+TO\s+([A-Z0-9-]+)", body) if g in names]
        p.calls = re.findall(r"CALL\s+[\"']([^\"']+)[\"']", p.body, re.I)
        p.copies = re.findall(r"COPY\s+([A-Z0-9-]+)", body)
        words = set(re.findall(r"[A-Z0-9-]+", body))
        p.uses = sorted(words & data_names)
        p.files = sorted({f for f in words & file_names} | {owner[w] for w in words if w in owner and owner[w] in file_names})
        p.terminates = unconditional_tail(body, TERMINATOR)
        p.ends_with_goto = unconditional_tail(body, GOTO)
        stmts = re.split(rf"\s+(?=(?:{VERBS})\b)", p.body.strip().upper())
        p.rules = [s.strip() for s in stmts if s.split(" ")[0] in RULE_VERBS]

    unsupported: list[str] = []  # binary COMP/COMP-5/BINARY-xxx are supported since cobol_rt gained wrap_binary()
    return Analysis(program_id, items, paras, copies + [c for p in paras for c in p.copies], _reachable(paras),
                    files, fmt, used, missing, unsupported, find_risks("\n".join(t for _, t in lines)), len(source.splitlines()))


def _reachable(paras: list[Paragraph]) -> set[str]:
    if not paras:
        return set()
    by_name = {p.name: p for p in paras}
    order = [p.name for p in paras]
    seen: set[str] = set()
    flowed: set[str] = set()

    def run(name: str):  # executed via PERFORM: returns afterwards, but its GO TOs may escape
        if name in seen:
            return
        seen.add(name)
        for t in by_name[name].performs:
            run(t)
        for g in by_name[name].gotos:
            flow(order.index(g))

    def flow(i: int):  # sequential flow with fall-through until a terminator or unconditional GO TO
        while i < len(order):
            name = order[i]
            if name in flowed:
                return
            flowed.add(name)
            run(name)
            if by_name[name].terminates or by_name[name].ends_with_goto:
                return
            i += 1

    flow(0)
    return seen
