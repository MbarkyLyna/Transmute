# Hand-written reference translation (oracle for the test suite, not LLM output).
import sys

from cobol_rt import accept, comp3, display_num, edit, move, store

PIC = "--,--9.99"
w = {}


def read_input():
    w["IN"] = accept(sys.stdin.readline(), 5, 2, signed=True)
    w["RATE"] = accept(sys.stdin.readline(), 2, 2)
    w["AMT"] = move(w["IN"], 5, 2, signed=True)
    w["CODE"] = move(w["IN"], 4, 0)


def compute_fee():
    w["FEE"] = store(w["AMT"] * w["RATE"] / 100, 5, 2, rounded=True, signed=True)
    print("AMOUNT " + edit(w["AMT"], PIC))
    print("FEE    " + edit(w["FEE"], PIC))
    print("AMT=[" + display_num(w["AMT"], 5, 2, True) + "]")
    print("FEE=[" + display_num(w["FEE"], 5, 2, True) + "]")
    print("CODE=[" + display_num(w["CODE"], 4, 0) + "]")


def dump_bytes():
    for label, raw in (("AMT", comp3(w["AMT"], 5, 2, True)), ("FEE", comp3(w["FEE"], 5, 2, True)),
                       ("CODE", comp3(w["CODE"], 4, 0, False))):
        for i, b in enumerate(raw, 1):
            print(f"{label} BYTE {i} = " + display_num(b, 3, 0))


def main():
    read_input()
    compute_fee()
    dump_bytes()


if __name__ == "__main__":
    main()
