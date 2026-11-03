# MOCK attempt 1: plausible but wrong (float maths, no ACCEPT truncation, no size error).
w = {}


def read_input():
    w["qty"] = int(float(input()))
    w["price"] = float(input())
    w["pct"] = float(input())


def compute_amounts():
    w["gross"] = w["qty"] * w["price"]
    w["disc"] = round(w["gross"] * w["pct"] / 100, 2)
    w["net"] = w["gross"] - w["disc"]
    w["tax"] = round(w["net"] * 0.19, 2)
    w["total"] = w["net"] + w["tax"]


def fmt(v):
    return f"{v:12,.2f}"


def print_result():
    print("GROSS:    " + fmt(w["gross"]))
    print("DISCOUNT: " + fmt(w["disc"]))
    print("NET:      " + fmt(w["net"]))
    print("VAT 19%:  " + fmt(w["tax"]))
    print("TOTAL:    " + fmt(w["total"]))


def main():
    read_input()
    compute_amounts()
    print_result()


if __name__ == "__main__":
    main()
