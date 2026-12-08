"""COBOL semantics for generated Python (GnuCOBOL 3.1 behaviour, verified against cobc).

Standalone on purpose: the sandbox copies this single file next to the generated code.
Covered: DISPLAY numerics (unsigned/signed), ROUNDED, ON SIZE ERROR, ACCEPT into numeric
fields, edited pictures made of Z 9 , . and literal characters.
Not covered: COMP/COMP-3, floating point, sign-edited pictures (CR, DB, +, -, $ floating).
"""
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, getcontext

getcontext().prec = 60


class SizeError(Exception):
    """Raised by store(..., size_error=True) when high-order digits would be lost."""


def D(x) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


def store(value, ints: int, decs: int, rounded: bool = False,
          size_error: bool = False, signed: bool = False, keep_neg_zero: bool = False) -> Decimal:
    """Value as stored in PIC [S]9(ints)V9(decs).

    rounded=False truncates toward zero; rounded=True rounds half away from zero.
    Overflow: with size_error=True raise SizeError (target must stay unchanged);
    otherwise keep the low-order digits (GnuCOBOL default).
    Unsigned fields keep the absolute value.
    """
    v = D(value).quantize(Decimal(1).scaleb(-decs), rounding=ROUND_HALF_UP if rounded else ROUND_DOWN)
    limit = Decimal(10) ** ints
    if abs(v) >= limit:
        if size_error:
            raise SizeError()
        v = (abs(v) % limit) * (1 if v >= 0 else -1)
    if v == 0 and not (signed and keep_neg_zero and v.is_signed()):
        v = abs(v)  # COMPUTE/ADD results never leave a negative zero (observed in GnuCOBOL)
    return v if signed else abs(v)


def move(value, ints: int, decs: int, signed: bool = False) -> Decimal:
    """MOVE numeric TO numeric: like store() truncating, but a negative zero stays negative (COMP-3 byte 0D)."""
    return store(value, ints, decs, signed=signed, keep_neg_zero=True)


def accept(line: str, ints: int, decs: int, signed: bool = False) -> Decimal:
    """ACCEPT from stdin into a numeric DISPLAY field.

    GnuCOBOL copies the input as alphanumeric truncated to the field's byte length
    (ints + decs; '.' and the sign are NOT counted), then converts it. So '12.5' into
    PIC 9(2)V9 (3 bytes) becomes '12.' -> 12.0.
    """
    chunk = line.rstrip("\r\n")[: ints + decs]
    neg, seen_dot, ip, fp = False, False, "", ""
    for ch in chunk:
        if ch.isdigit():
            if seen_dot:
                fp += ch
            else:
                ip += ch
        elif ch == "." and not seen_dot:
            seen_dot = True
        elif ch == "-":
            neg = True
    v = Decimal((ip or "0") + "." + (fp or "0"))
    return store(v.copy_negate() if (neg and signed) else v, ints, decs, signed=signed, keep_neg_zero=True)


def _expand(pic: str) -> str:
    out, i = "", 0
    while i < len(pic):
        if pic[i] == "(":
            j = pic.index(")", i)
            out += pic[i - 1] * (int(pic[i + 1:j]) - 1)
            i = j + 1
        else:
            out += pic[i]
            i += 1
    return out


_SIGNS = "+-$"


def _cells(pic: str):
    """Parse an edited picture into (cells, trailing). cell = (kind, char)."""
    pic = _expand(pic.upper())
    trailing = ""
    for t in ("CR", "DB"):
        if pic.endswith(t):
            trailing, pic = t, pic[:-2]
            break
    else:
        if len(pic) > 1 and pic[-1] in "+-":
            trailing, pic = pic[-1], pic[:-1]
    cells, i, float_sym = [], 0, None
    if pic and pic[0] in _SIGNS:
        c, j = pic[0], 0
        while j < len(pic) and pic[j] in (c, ","):
            j += 1
        run = pic[:j]
        if run.count(c) >= 2:  # floating insertion: first symbol is a slot, the others are digit positions
            float_sym, first = c, True
            for ch in run:
                cells.append(("slot", c) if (ch == c and first) else (("ins", ",") if ch == "," else ("float", c)))
                first = first and ch != c
            i = j
        else:  # single fixed sign / currency symbol
            cells.append(("fixed", c))
            i = 1
    for ch in pic[i:]:
        if ch == ".":
            cells.append(("point", "."))
        elif ch in "Z*9":
            cells.append(({"Z": "Z", "*": "star", "9": "9"}[ch], ch))
        else:
            cells.append(("ins", ch))
    return cells, trailing, float_sym


def edit(value, pic: str) -> str:
    """MOVE numeric TO numeric-edited field (GnuCOBOL behaviour, verified by differential test).

    Supported: Z 9 * , . B 0 / ; fixed or floating + - $ ; trailing + - CR DB.
    Not supported: DECIMAL-POINT IS COMMA, BLANK WHEN ZERO, CURRENCY SIGN clause, P/V scaling.
    """
    cells, trailing, float_sym = _cells(pic)
    pt = next((k for k, c in enumerate(cells) if c[0] == "point"), len(cells))
    is_dig = lambda c: c[0] in ("float", "Z", "star", "9")  # noqa: E731
    n_int = sum(is_dig(c) for c in cells[:pt])
    n_dec = sum(is_dig(c) for c in cells[pt:])
    v = D(value)
    full = abs(v).quantize(Decimal(1).scaleb(-n_dec), rounding=ROUND_DOWN)
    mag = abs(store(v, n_int, n_dec))
    # GnuCOBOL aligns a leading sign/currency symbol like one extra digit position: if the source digit
    # that lands there is nonzero, zero suppression is switched off and the value counts as non-zero.
    slot_nz = bool(cells) and cells[0][0] in ("slot", "fixed") and int(full // Decimal(10) ** n_int) % 10 != 0
    neg = v < 0 and (mag != 0 or slot_nz)  # negative that truncates to zero prints as positive
    neg_trailing = v < 0  # trailing + / - use the raw sign (observed)
    digits = str(int(mag.scaleb(n_dec))).zfill(n_int + n_dec)
    first_dig = next((c for c in cells if is_dig(c)), None)
    suppressing = first_dig is not None and first_dig[0] != "9" and not slot_nz
    star = any(c[0] == "star" for c in cells)
    fill = "*" if star else " "
    sym = {"+": "-" if neg else "+", "-": "-" if neg else " ", "$": "$"}
    out, di, placed = [], 0, float_sym is None
    for k, (kind, ch) in enumerate(cells):
        if kind == "slot":
            out.append(fill)
        elif kind == "fixed":
            out.append(sym[ch] if ch != "$" else "$")
        elif kind in ("float", "Z", "star", "9"):
            d = digits[di]
            di += 1
            if kind != "9" and suppressing and d == "0":
                out.append(fill)
            else:
                if not placed:
                    out[k - 1] = sym[float_sym]
                    placed = True
                suppressing = False
                out.append(d)
        elif kind == "point":
            if suppressing and not placed and k > 0:
                out[k - 1] = sym[float_sym]
                placed = True
            suppressing = False
            out.append(".")
        else:  # simple insertion
            out.append(fill if (suppressing and ch in ",B0/") else (" " if ch == "B" else ch))
    if trailing in ("+", "-"):
        out.append("-" if neg_trailing else ("+" if trailing == "+" else " "))
    elif trailing in ("CR", "DB"):
        out.append(trailing if neg else "  ")
    return "".join(out)


def accept_str(line: str, n: int) -> str:
    """ACCEPT into PIC X(n): truncated or space-padded to n characters."""
    return line.rstrip("\r\n")[:n].ljust(n)


def read_line() -> str:
    """Next stdin line, or '' at end of input (an ACCEPT with no input leaves the field at zero/spaces)."""
    import sys
    return sys.stdin.readline()


def display_num(value, ints: int, decs: int, signed: bool = False) -> str:
    """DISPLAY of a numeric field: zero padded, decimal point shown, leading '+'/'-' if signed."""
    v = D(value)
    width = ints + decs + (1 if decs else 0)
    body = format(abs(v), f"0{width}.{decs}f")
    return (("-" if v < 0 else "+") + body) if signed else body


def comp3(value, ints: int, decs: int, signed: bool = True) -> bytes:
    """Bytes of a PIC [S]9(ints)V9(decs) COMP-3 field: BCD digits + sign nibble (C +, D -, F unsigned)."""
    v = store(value, ints, decs, signed=signed, keep_neg_zero=True)
    digits = str(int(abs(v).scaleb(decs))).zfill(ints + decs)
    if (ints + decs) % 2 == 0:
        digits = "0" + digits
    return bytes.fromhex(digits + (("D" if (v < 0 or v.is_signed()) else "C") if signed else "F"))


def from_comp3(raw: bytes, decs: int) -> Decimal:
    h = raw.hex()
    v = Decimal(int(h[:-1] or "0")).scaleb(-decs)
    return -v if h[-1] in "bBdD" else v


def field_num(text: str, decs: int, signed: bool = False) -> Decimal:
    """Numeric DISPLAY field read from a record area: digits with implied decimal point."""
    t = text.strip()
    neg = t.startswith("-") or t.endswith("-")
    d = "".join(ch for ch in t if ch.isdigit()) or "0"
    v = Decimal(int(d)).scaleb(-decs)
    return -v if (neg and signed) else v


class StopRun(Exception):
    """STOP RUN / GOBACK from anywhere (also inside run_flow)."""


def run_flow(paragraphs, start=None):
    """Execute paragraphs [(name, fn), ...] in source order with GO TO support.
    Each fn returns the NAME of the paragraph to jump to (GO TO) or None to fall through.
    Raise StopRun for STOP RUN."""
    names = [n for n, _ in paragraphs]
    fns = dict(paragraphs)
    i = names.index(start) if start else 0
    try:
        while i < len(names):
            nxt = fns[names[i]]()
            i = names.index(nxt) if isinstance(nxt, str) else i + 1
    except StopRun:
        pass


class SeqFile:
    """ORGANIZATION IS LINE SEQUENTIAL file with FILE STATUS in .status ('00', '10' EOF, '35' missing)."""

    def __init__(self, name: str, mode: str):
        import os
        self.name, self.mode, self.status, self._lines, self._pos = name, mode, "00", [], 0
        if mode == "input":
            if not os.path.exists(name):
                self.status = "35"
                return
            raw = open(name, newline="").read()
            self._lines = raw.split("\n")
            if self._lines and self._lines[-1] == "":
                self._lines.pop()
            self._lines = [ln.rstrip("\r") for ln in self._lines]
        else:
            self._fh = open(name, "a" if mode == "extend" else "w", newline="")

    def read(self, n: int):
        """Next record padded/truncated to n chars, or None at end (status '10')."""
        if self._pos >= len(self._lines):
            self.status = "10"
            return None
        self.status = "00"
        rec = self._lines[self._pos][:n].ljust(n)
        self._pos += 1
        return rec

    def write(self, record: str):
        self._fh.write(record.rstrip(" ") + "\n")
        self.status = "00"

    def close(self):
        if self.mode != "input" and hasattr(self, "_fh"):
            self._fh.close()


# ---- binary fields -------------------------------------------------------------------------------------------
# COMP / COMP-4 / BINARY (with a PIC): value is truncated to the PIC digits exactly like a DISPLAY field, so use
#   store()/move()/display_num(). Only the stored bytes differ: comp_bytes(..., native=False) is big-endian.
# COMP-5 and BINARY-CHAR/SHORT/LONG/DOUBLE: the PIC is ignored, the value wraps like a two's complement integer of
#   the field's byte size, bytes are little-endian, DISPLAY shows the full capacity digits of the byte size.
_CAP = {1: 3, 2: 5, 4: 10, 8: 19}  # digits shown by DISPLAY for a binary field of n bytes


def binary_size(digits: int) -> int:
    """Bytes of a binary field with this many PIC digits (GnuCOBOL default binary-size 1-2-4-8)."""
    return 1 if digits <= 2 else 2 if digits <= 4 else 4 if digits <= 9 else 8


def wrap_binary(value, ints: int, decs: int, signed: bool = True, nbytes: int | None = None) -> Decimal:
    """Assign to a COMP-5 / BINARY-xxx field: truncate decimals, then wrap to the byte size."""
    nb = nbytes or binary_size(ints + decs)
    bits = 8 * nb
    iv = int(D(value).scaleb(decs))  # truncates toward zero
    if not signed:
        iv = abs(iv) % (1 << bits)
    else:
        iv = ((iv + (1 << (bits - 1))) % (1 << bits)) - (1 << (bits - 1))
    return Decimal(iv).scaleb(-decs)


def display_binary(value, ints: int, decs: int, signed: bool = True, nbytes: int | None = None) -> str:
    """DISPLAY of a COMP-5 / BINARY-xxx field (capacity digits of the byte size)."""
    nb = nbytes or binary_size(ints + decs)
    return display_num(value, _CAP[nb] - decs, decs, signed)


def comp_bytes(value, ints: int, decs: int, signed: bool = True, native: bool = False, nbytes: int | None = None) -> bytes:
    """Stored bytes of a binary field. native=False: COMP (big-endian); native=True: COMP-5/BINARY-xxx (little-endian)."""
    nb = nbytes or binary_size(ints + decs)
    iv = int(D(value).scaleb(decs))
    return (iv % (1 << (8 * nb))).to_bytes(nb, "little" if native else "big")
