---
name: json-flatten
description: Flatten nested JSON (objects and arrays) into dot-path key/value rows for diffing, CSV export, or schema discovery.
tags: json, flatten, transform, schema, export, nested
deps:
---

# json-flatten

## When to use

You have deeply nested JSON (API response, config, export) and need a flat
key/value view -- to diff two payloads, load into a table, or enumerate the
schema.

## Usage

```
python3 scripts/main.py <file.json>        # or: cat x.json | python3 scripts/main.py -
```

## Output

JSON object on stdout mapping dot-paths (arrays as [i]) to leaf values.
