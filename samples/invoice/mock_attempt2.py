# MOCK attempt 2: correct translation using cobol_rt.
import sys

from cobol_rt import D, SizeError, accept, edit, store

PIC_OUT = "Z,ZZZ,ZZ9.99"
w = {}


def read_input():
    w["QTY"] = accept(sys.stdin.readline(), 4, 0)
    w["PRICE"] = accept(sys.stdin.readline(), 5, 2)
    w["DISC_PCT"] = accept(sys.stdin.readline(), 2, 1)


def fail_overflow():
    print("ERROR: GROSS OVERFLOW")
    raise SystemExit(0)


def compute_amounts():
    try:
        w["GROSS"] = store(w["QTY"] * w["PRICE"], 7, 2, size_error=True)
    except SizeError:
        fail_overflow()
    w["DISC"] = store(w["GROSS"] * w["DISC_PCT"] / 100, 7, 2, rounded=True)
    w["NET"] = store(w["GROSS"] - w["DISC"], 7, 2)
    w["TAX"] = store(w["NET"] * D("0.19"), 7, 2, rounded=True)
    w["TOTAL"] = store(w["NET"] + w["TAX"], 7, 2)


def print_result():
    print("GROSS:    " + edit(w["GROSS"], PIC_OUT))
    print("DISCOUNT: " + edit(w["DISC"], PIC_OUT))
    print("NET:      " + edit(w["NET"], PIC_OUT))
    print("VAT 19%:  " + edit(w["TAX"], PIC_OUT))
    print("TOTAL:    " + edit(w["TOTAL"], PIC_OUT))


def main():
    read_input()
    compute_amounts()
    print_result()


if __name__ == "__main__":
    main()
