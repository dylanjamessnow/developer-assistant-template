import argparse
import csv
import json
import sys


def infer_type(values):
    non_null = [v for v in values if v != ""]
    if not non_null:
        return "empty"
    for cast, label in ((int, "int"), (float, "float")):
        try:
            for v in non_null:
                cast(v)
            return label
        except ValueError:
            continue
    return "str"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--sample", type=int, default=3)
    args = ap.parse_args()

    with open(args.file, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None:
            print(json.dumps({"rows": 0, "columns": []}))
            return 0
        cols = {name: [] for name in header}
        rows = 0
        for row in reader:
            rows += 1
            for name, value in zip(header, row):
                cols[name].append(value)

    out = {"rows": rows, "columns": []}
    for name, values in cols.items():
        nulls = sum(1 for v in values if v == "")
        out["columns"].append(
            {
                "name": name,
                "inferred_type": infer_type(values),
                "null_rate": round(nulls / rows, 4) if rows else 0.0,
                "sample": [v for v in values if v != ""][: args.sample],
            }
        )
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
