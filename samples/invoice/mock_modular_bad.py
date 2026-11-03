# MOCK (canned) wrong first-pass versions: float maths, no ACCEPT truncation, no size error.
def p_READ_INPUT():
    w["WS-QTY"] = Decimal(int(float(sys.stdin.readline())))
    w["WS-PRICE"] = Decimal(sys.stdin.readline().strip())
    w["WS-DISC-PCT"] = Decimal(sys.stdin.readline().strip())


def p_COMPUTE_AMOUNTS():
    w["WS-GROSS"] = w["WS-QTY"] * w["WS-PRICE"]
    w["WS-DISC"] = Decimal(round(float(w["WS-GROSS"] * w["WS-DISC-PCT"] / 100), 2))
    w["WS-NET"] = w["WS-GROSS"] - w["WS-DISC"]
    w["WS-TAX"] = Decimal(round(float(w["WS-NET"] * Decimal("0.19")), 2))
    w["WS-TOTAL"] = w["WS-NET"] + w["WS-TAX"]
