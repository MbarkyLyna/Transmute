# Hand-written reference translation (oracle for the test suite, not LLM output).
import sys

from cobol_rt import D, SizeError, accept, display_num, edit, store

PIC_OUT = "Z,ZZZ,ZZ9.99"
w = {"YEAR": D("0")}


def read_input():
    w["PRINCIPAL"] = accept(sys.stdin.readline(), 6, 2)
    w["RATE"] = accept(sys.stdin.readline(), 2, 2)
    w["YEARS"] = accept(sys.stdin.readline(), 2, 0)


def fail_overflow():
    print("OVERFLOW IN YEAR " + display_num(w["YEAR"], 2, 0))
    raise SystemExit(0)


def year_step():
    w["YEAR"] = store(w["YEAR"] + 1, 2, 0)
    w["INT"] = store(w["BAL"] * w["RATE"] / 100, 6, 2, rounded=True)
    try:
        w["BAL"] = store(w["BAL"] + w["INT"], 6, 2, size_error=True)
    except SizeError:
        fail_overflow()
    print("YEAR " + display_num(w["YEAR"], 2, 0) + " BALANCE " + edit(w["BAL"], PIC_OUT))


def print_final():
    print("PRINCIPAL: " + display_num(w["PRINCIPAL"], 6, 2))
    print("YEARS: " + display_num(w["YEARS"], 2, 0))
    print("FINAL: " + edit(w["BAL"], PIC_OUT))


def main():
    read_input()
    w["BAL"] = w["PRINCIPAL"]
    while not w["YEAR"] >= w["YEARS"]:
        year_step()
    print_final()


if __name__ == "__main__":
    main()
