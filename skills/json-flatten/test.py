import json
import subprocess
import sys
from pathlib import Path

payload = json.dumps({"a": {"b": [1, {"c": "x"}]}, "d": None})
p = subprocess.run(
    [sys.executable, str(Path(__file__).parent / "scripts" / "main.py"), "-"],
    input=payload,
    capture_output=True,
    text=True,
)
assert p.returncode == 0, p.stderr
out = json.loads(p.stdout)
assert out["a.b[0]"] == 1
assert out["a.b[1].c"] == "x"
assert out["d"] is None
print("ok")
