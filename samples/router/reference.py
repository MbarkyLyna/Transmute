# Hand-written reference translation (oracle for the test suite, not LLM output).
import sys

from cobol_rt import D, SizeError, StopRun, accept, accept_str, display_num, edit, run_flow, store

w = {"TOTAL": D("0"), "COUNT": D("0")}


def main_para():
    print("READY")


def read_loop():
    w["CMD"] = accept_str(sys.stdin.readline(), 1)
    w["COUNT"] = store(w["COUNT"] + 1, 2, 0)
    if w["CMD"] == "E":
        return "FINISH"
    if w["CMD"] == "A":
        return "DO-ADD"
    if w["CMD"] == "S":
        return "DO-SUB"
    print("BAD COMMAND " + w["CMD"])
    return "READ-LOOP"


def do_add():
    w["AMT"] = accept(sys.stdin.readline(), 4, 2)
    try:
        w["TOTAL"] = store(w["TOTAL"] + w["AMT"], 5, 2, size_error=True, signed=True)
    except SizeError:
        return "OVERFLOW-EXIT"
    return "SHOW-TOTAL"


def do_sub():
    w["AMT"] = accept(sys.stdin.readline(), 4, 2)
    try:
        w["TOTAL"] = store(w["TOTAL"] - w["AMT"], 5, 2, size_error=True, signed=True)
    except SizeError:
        return "OVERFLOW-EXIT"


def show_total():
    print("TOTAL " + edit(w["TOTAL"], "-ZZ,ZZ9.99"))
    return "READ-LOOP"


def overflow_exit():
    print("OVERFLOW")
    return "FINISH"


def finish():
    print("COMMANDS: " + display_num(w["COUNT"], 2, 0))
    raise StopRun


def main():
    run_flow([("MAIN-PARA", main_para), ("READ-LOOP", read_loop), ("DO-ADD", do_add), ("DO-SUB", do_sub),
              ("SHOW-TOTAL", show_total), ("OVERFLOW-EXIT", overflow_exit), ("FINISH", finish)])


if __name__ == "__main__":
    main()
