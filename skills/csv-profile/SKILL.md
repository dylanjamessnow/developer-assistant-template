---
name: csv-profile
description: Profile a CSV file before working with it -- row count, columns, inferred types, null rates, sample values.
tags: csv, data, profiling, inspect, dataset, columns
deps:
---

# csv-profile

## When to use

You were handed a CSV and need to understand its shape before writing any
transform, load, or analysis against it. Run this instead of eyeballing head().

## Usage

```
python3 scripts/main.py <file.csv> [--sample N]
```

## Arguments

- `file.csv` -- path to the CSV
- `--sample N` -- values to sample per column (default 3)

## Output

JSON on stdout: rows, columns[{name, inferred_type, null_rate, sample}].
