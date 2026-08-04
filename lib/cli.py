"""Zero-dependency CLI over skills_lib.

Usage:
  python3 lib/cli.py index
  python3 lib/cli.py search "profile a csv"
  python3 lib/cli.py show csv-profile
  python3 lib/cli.py run csv-profile -- /path/to/file.csv
  python3 lib/cli.py test csv-profile      # or: test --all
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402


def main() -> int:
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return 1
    cmd, rest = argv[0], argv[1:]

    if cmd == "index":
        n = lib.build_index()
        print(f"indexed {n} skills -> {lib.INDEX_DB}")
        return 0

    if cmd == "search":
        for hit in lib.search(" ".join(rest)):
            desc = hit["description"][:110]
            print(f"{hit['name']:28} [{hit['source']}] {desc}")
        return 0

    if cmd == "show":
        info = lib.inspect(rest[0])
        if not info:
            print(f"unknown skill: {rest[0]}", file=sys.stderr)
            return 1
        print(info["skill_md"])
        return 0

    if cmd == "run":
        args = rest[1:]
        if args and args[0] == "--":
            args = args[1:]
        result = lib.run(rest[0], args)
        print(json.dumps(result, indent=2))
        return 0 if result["ok"] else 1

    if cmd == "test":
        if rest == ["--all"]:
            names = [s.name for s in lib.scan() if s.test.exists()]  # vendors have no tests
        else:
            names = rest
        failed = 0
        for name in names:
            result = lib.run_test(name)
            status = "PASS" if result["ok"] else "FAIL"
            print(f"{status}  {name}")
            if not result["ok"]:
                failed += 1
                print(result.get("stderr") or result.get("error", ""), file=sys.stderr)
        return 1 if failed else 0

    print(f"unknown command: {cmd}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
