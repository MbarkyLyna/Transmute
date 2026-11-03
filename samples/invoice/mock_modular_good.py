# MOCK (canned) modular translation of INVOICE: correct. Not produced by a model.
def p_MAIN_PARA():
    p_READ_INPUT()
    p_COMPUTE_AMOUNTS()
    p_PRINT_RESULT()
    raise StopRun


def p_READ_INPUT():
    w["WS-QTY"] = accept(sys.stdin.readline(), 4, 0)
    w["WS-PRICE"] = accept(sys.stdin.readline(), 5, 2)
    w["WS-DISC-PCT"] = accept(sys.stdin.readline(), 2, 1)


def p_COMPUTE_AMOUNTS():
    try:
        w["WS-GROSS"] = store(w["WS-QTY"] * w["WS-PRICE"], 7, 2, size_error=True)
    except SizeError:
        p_FAIL_OVERFLOW()
    w["WS-DISC"] = store(w["WS-GROSS"] * w["WS-DISC-PCT"] / 100, 7, 2, rounded=True)
    w["WS-NET"] = store(w["WS-GROSS"] - w["WS-DISC"], 7, 2)
    w["WS-TAX"] = store(w["WS-NET"] * D("0.19"), 7, 2, rounded=True)
    w["WS-TOTAL"] = store(w["WS-NET"] + w["WS-TAX"], 7, 2)


def p_PRINT_RESULT():
    print("GROSS:    " + edit(w["WS-GROSS"], "Z,ZZZ,ZZ9.99"))
    print("DISCOUNT: " + edit(w["WS-DISC"], "Z,ZZZ,ZZ9.99"))
    print("NET:      " + edit(w["WS-NET"], "Z,ZZZ,ZZ9.99"))
    print("VAT 19%:  " + edit(w["WS-TAX"], "Z,ZZZ,ZZ9.99"))
    print("TOTAL:    " + edit(w["WS-TOTAL"], "Z,ZZZ,ZZ9.99"))


def p_FAIL_OVERFLOW():
    print("ERROR: GROSS OVERFLOW")
    raise StopRun
