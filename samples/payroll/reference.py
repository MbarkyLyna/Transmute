# Hand-written reference translation (oracle for the test suite, not LLM output).
import sys

from cobol_rt import D, accept, accept_str, display_num, edit, store

PIC_OUT = "Z,ZZZ,ZZ9.99"
w = {}


def read_input():
    w["GRADE"] = accept_str(sys.stdin.readline(), 1)
    w["HOURS"] = accept(sys.stdin.readline(), 3, 1)
    w["RATE"] = accept(sys.stdin.readline(), 3, 2)


def compute_pay():
    if w["HOURS"] > 40:
        w["BASE"] = store(40 * w["RATE"], 7, 2, signed=True)
        w["OT"] = store((w["HOURS"] - 40) * w["RATE"] * D("1.5"), 7, 2, rounded=True, signed=True)
    else:
        w["BASE"] = store(w["HOURS"] * w["RATE"], 7, 2, signed=True)
        w["OT"] = D("0.00")
    g = w["GRADE"]
    if g == "A":
        bonus = D("500.00")
    elif "B" <= g <= "D":
        bonus = D("150.25")
    else:
        bonus = D("0")
    w["BONUS"] = store(bonus, 5, 2, signed=True)
    w["NET"] = store(w["BASE"] + w["OT"] + w["BONUS"] - D("400.00"), 7, 2, signed=True)
    w["ADJ"] = store(w["NET"] * D("0.015"), 7, 2, rounded=True, signed=True)


def print_result():
    print("NET: " + display_num(w["NET"], 7, 2, True))
    print("ADJ: " + display_num(w["ADJ"], 7, 2, True))
    print("ABS: " + edit(w["NET"], PIC_OUT))
    if w["NET"] < 0:
        print("STATUS: NEGATIVE")
    else:
        print("STATUS: OK")


def main():
    read_input()
    compute_pay()
    print_result()


if __name__ == "__main__":
    main()
