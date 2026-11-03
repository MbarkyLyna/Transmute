# Hand-written reference translation (oracle for the test suite, not LLM output).
from cobol_rt import D, SeqFile, field_num, display_num, edit, store

w = {"EOF": "N", "BAL": D("0"), "NREAD": D("0"), "NERR": D("0")}


def open_files():
    w["TRANS"] = SeqFile("TRANS.DAT", "input")
    if w["TRANS"].status != "00":
        print("FILE ERROR " + w["TRANS"].status)
        raise SystemExit(0)
    w["REPORT"] = SeqFile("REPORT.TXT", "output")


def process_all():
    rec = w["TRANS"].read(14)
    if rec is None:
        w["EOF"] = "Y"
    else:
        apply_trans(rec)


def apply_trans(rec):
    acct, ttype, amt = rec[0:6], rec[6], field_num(rec[7:14], 2)
    w["NREAD"] = store(w["NREAD"] + 1, 3, 0)
    if ttype == "D":
        w["BAL"] = store(w["BAL"] + amt, 6, 2, signed=True)
        kind = "DEPOSIT"
    elif ttype == "W":
        w["BAL"] = store(w["BAL"] - amt, 6, 2, signed=True)
        kind = "WITHDRAW"
    else:
        w["NERR"] = store(w["NERR"] + 1, 3, 0)
        kind = "REJECT"
    line = acct + " " + kind.ljust(8) + " " + edit(amt, "ZZ,ZZ9.99") + " " + edit(w["BAL"], "-ZZ,ZZ9.99")
    w["REPORT"].write(line)


def close_files():
    w["TRANS"].close()
    w["REPORT"].close()


def summary():
    print("RECORDS: " + display_num(w["NREAD"], 3, 0) + " ERRORS: " + display_num(w["NERR"], 3, 0))
    print("BALANCE: " + edit(w["BAL"], "-ZZZ,ZZ9.99"))


def main():
    open_files()
    while w["EOF"] != "Y":
        process_all()
    close_files()
    summary()


if __name__ == "__main__":
    main()
