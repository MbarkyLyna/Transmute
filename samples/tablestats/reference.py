# Hand-written reference translation (oracle for the test suite, not LLM output).
import sys

from cobol_rt import D, accept, display_num, edit, store

PIC_OUT = "Z,ZZZ,ZZ9.99"
w = {"ITEM": [D("0")] * 10}


def read_input():
    w["N"] = accept(sys.stdin.readline(), 2, 0)
    if w["N"] > 10:
        w["N"] = D(10)
    for i in range(int(w["N"])):
        w["ITEM"][i] = accept(sys.stdin.readline(), 5, 2)


def stats():
    n = w["N"]
    w["SUM"] = D("0")
    w["MAX"] = D("0")
    for i in range(int(n)):
        w["SUM"] = store(w["SUM"] + w["ITEM"][i], 7, 2)
        if w["ITEM"][i] > w["MAX"]:
            w["MAX"] = w["ITEM"][i]
    w["AVG"] = store(w["SUM"] / n, 7, 2, rounded=True)
    w["AVGT"] = store(w["SUM"] / n, 7, 2)
    w["QUOT"] = store(w["SUM"] / n, 7, 0)
    w["REM"] = store(w["SUM"] - w["QUOT"] * n, 2, 2)


def print_result():
    print("COUNT: " + edit(w["N"], "Z9"))
    for i in range(int(w["N"])):
        print("ITEM " + display_num(i + 1, 2, 0) + ": " + edit(w["ITEM"][i], PIC_OUT))
    print("SUM: " + edit(w["SUM"], PIC_OUT))
    print("MAX: " + edit(w["MAX"], PIC_OUT))
    print("AVG ROUNDED: " + edit(w["AVG"], PIC_OUT))
    print("AVG TRUNC: " + edit(w["AVGT"], PIC_OUT))
    print("QUOT: " + display_num(w["QUOT"], 7, 0) + " REM: " + display_num(w["REM"], 2, 2))


def main():
    read_input()
    if w["N"] == 0:
        print("NO DATA")
    else:
        stats()
        print_result()


if __name__ == "__main__":
    main()
