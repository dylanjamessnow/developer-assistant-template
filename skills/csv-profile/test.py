import json
import subprocess
import sys
import tempfile
from pathlib import Path

csv_text = "name,age,city\nalice,30,nyc\nbob,,boise\n"
with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
    f.write(csv_text)
    path = f.name

p = subprocess.run(
    [sys.executable, str(Path(__file__).parent / "scripts" / "main.py"), path],
    capture_output=True,
    text=True,
)
assert p.returncode == 0, p.stderr
out = json.loads(p.stdout)
assert out["rows"] == 2
age = next(c for c in out["columns"] if c["name"] == "age")
assert age["inferred_type"] == "int"
assert age["null_rate"] == 0.5
print("ok")
