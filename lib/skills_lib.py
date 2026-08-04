"""Core library: scan skill roots, FTS5 index, search, run, register.

Stdlib only. The MCP server (mcp/server.py) and CLI (lib/cli.py) are thin
wrappers over this module.
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent  # the engine (template) repo


def _find_home() -> Path:
    """The assistant home: where taps.yaml and the personal skills/ live.
    Resolution: $SKILLS_HOME, else the first of cwd-and-parents containing a
    taps.yaml (so running from a wrapper repo just works), else the engine
    repo itself (standalone mode)."""
    env = os.environ.get("SKILLS_HOME")
    if env:
        return Path(env).resolve()
    for p in [Path.cwd(), *Path.cwd().parents]:
        if (p / "taps.yaml").exists():
            return p
    return REPO_ROOT


HOME_DIR = _find_home()
INDEX_DB = HOME_DIR / ".index" / "skills.db"
DEFAULT_TIMEOUT = 120


@dataclass
class Skill:
    name: str
    description: str
    tags: list[str]
    root: Path
    path: Path
    deps: list[str] = field(default_factory=list)
    deprecated: bool = False

    @property
    def source(self) -> str:
        """'core' for the first (personal) root's skills, else the root's dir name."""
        return "core" if self.root == load_roots()[0] else self.root.name

    @property
    def entrypoint(self) -> Path:
        return self.path / "scripts" / "main.py"

    @property
    def test(self) -> Path:
        return self.path / "test.py"


def _parse_frontmatter(text: str) -> dict:
    """Minimal ----delimited frontmatter parser (no pyyaml). Handles quoted
    values and folded/literal scalars (>, >-, |, |-) common in vendor repos."""
    m = re.match(r"\A---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}
    out: dict[str, str] = {}
    lines = m.group(1).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line or line.startswith((" ", "\t", "#")) or ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v in (">", ">-", "|", "|-"):
            block = []
            while i < len(lines) and (not lines[i] or lines[i].startswith((" ", "\t"))):
                block.append(lines[i].strip())
                i += 1
            v = " ".join(b for b in block if b)
        out[k.strip()] = v.strip("'\"")
    return out


def load_roots(taps_file: Path | None = None) -> list[Path]:
    """Skill roots from taps.yaml: one '- path' per line under 'roots:'.
    Relative paths resolve against the taps.yaml location. First root is
    where register() writes (the personal skills root, by convention)."""
    taps = taps_file or HOME_DIR / "taps.yaml"
    if not taps.exists():
        taps = REPO_ROOT / "taps.yaml"
    roots: list[Path] = []
    if taps.exists():
        for line in taps.read_text().splitlines():
            line = line.strip()
            if line.startswith("- "):
                raw = os.path.expanduser(line[2:].strip())
                p = Path(raw)
                if not p.is_absolute():
                    p = taps.parent / p
                p = p.resolve()
                if p.is_dir():
                    roots.append(p)
    if not roots:
        roots = [HOME_DIR / "skills"] if (HOME_DIR / "skills").is_dir() else [REPO_ROOT / "skills"]
    return roots


def scan(roots: list[Path] | None = None) -> list[Skill]:
    skills: list[Skill] = []
    seen: set[str] = set()
    for root in roots or load_roots():
        for skill_md in sorted(root.rglob("SKILL.md")):
            rel_parts = skill_md.relative_to(root).parts
            if any(p.startswith((".", "_")) or p == "node_modules" for p in rel_parts):
                continue  # templates, hidden dirs, junk
            fm = _parse_frontmatter(skill_md.read_text(errors="replace"))
            name = fm.get("name") or skill_md.parent.name
            if name in seen:
                continue  # first root wins collisions
            seen.add(name)
            skills.append(
                Skill(
                    name=name,
                    description=fm.get("description", ""),
                    tags=[t.strip() for t in fm.get("tags", "").split(",") if t.strip()],
                    root=root,
                    path=skill_md.parent,
                    deps=[d.strip() for d in fm.get("deps", "").split(",") if d.strip()],
                    deprecated=fm.get("deprecated", "").lower() == "true",
                )
            )
    return skills


def build_index(roots: list[Path] | None = None) -> int:
    INDEX_DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(INDEX_DB)
    db.execute("DROP TABLE IF EXISTS skills")
    db.execute(
        "CREATE VIRTUAL TABLE skills USING fts5("
        "name, description, tags, path UNINDEXED, source UNINDEXED, has_script UNINDEXED)"
    )
    skills = [s for s in scan(roots) if not s.deprecated]
    db.executemany(
        "INSERT INTO skills VALUES (?, ?, ?, ?, ?, ?)",
        [
            (s.name, s.description, " ".join(s.tags), str(s.path), s.source,
             int(s.entrypoint.exists()))
            for s in skills
        ],
    )
    db.commit()
    db.close()
    return len(skills)


def search(query: str, limit: int = 8) -> list[dict]:
    if not INDEX_DB.exists():
        build_index()
    db = sqlite3.connect(INDEX_DB)
    # Sanitize into an OR-of-terms FTS query so raw user text can't break syntax.
    terms = [t for t in re.findall(r"[A-Za-z0-9_]+", query) if len(t) > 1]
    if not terms:
        return []
    fts = " OR ".join(terms)
    rows = db.execute(
        "SELECT name, description, tags, path, source, has_script, bm25(skills) AS score "
        "FROM skills WHERE skills MATCH ? ORDER BY score LIMIT ?",
        (fts, limit),
    ).fetchall()
    db.close()
    return [
        {
            "name": r[0], "description": r[1], "tags": r[2], "path": r[3],
            "source": r[4], "has_script": bool(r[5]), "score": round(r[6], 3),
        }
        for r in rows
    ]


def get(name: str) -> Skill | None:
    return next((s for s in scan() if s.name == name), None)


def inspect(name: str) -> dict | None:
    s = get(name)
    if not s:
        return None
    return {
        "name": s.name,
        "description": s.description,
        "tags": s.tags,
        "deps": s.deps,
        "skill_md": (s.path / "SKILL.md").read_text(),
        "script": s.entrypoint.read_text() if s.entrypoint.exists() else None,
    }


def run(name: str, args: list[str], timeout: int = DEFAULT_TIMEOUT) -> dict:
    s = get(name)
    if not s:
        return {"ok": False, "error": f"unknown skill: {name}"}
    if s.deprecated:
        return {"ok": False, "error": f"skill is deprecated: {name}"}
    if not s.entrypoint.exists():
        return {"ok": False, "error": f"no entrypoint: {s.entrypoint}"}
    try:
        p = subprocess.run(
            [sys.executable, str(s.entrypoint), *args],
            cwd=s.path,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timeout after {timeout}s"}
    return {
        "ok": p.returncode == 0,
        "returncode": p.returncode,
        "stdout": p.stdout[-20000:],
        "stderr": p.stderr[-5000:],
    }


def run_test(name: str, timeout: int = DEFAULT_TIMEOUT) -> dict:
    s = get(name)
    if not s:
        return {"ok": False, "error": f"unknown skill: {name}"}
    if not s.test.exists():
        return {"ok": False, "error": f"no test.py: {s.name}"}
    try:
        p = subprocess.run(
            [sys.executable, str(s.test)],
            cwd=s.path,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"test timeout after {timeout}s"}
    return {"ok": p.returncode == 0, "stdout": p.stdout[-5000:], "stderr": p.stderr[-5000:]}


_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")


def register(name: str, skill_md: str, script: str, test: str) -> dict:
    """Write a new skill into the core root, gated on its test passing."""
    if not _NAME_RE.match(name):
        return {"ok": False, "error": "name must be kebab-case [a-z0-9-]"}
    if get(name):
        return {"ok": False, "error": f"skill exists: {name} (use a new name or deprecate first)"}
    if "---" not in skill_md or "description:" not in skill_md:
        return {"ok": False, "error": "SKILL.md must have frontmatter with a description"}
    dest = load_roots()[0] / name
    (dest / "scripts").mkdir(parents=True)
    (dest / "SKILL.md").write_text(skill_md)
    (dest / "scripts" / "main.py").write_text(script)
    (dest / "test.py").write_text(test)
    build_index()
    result = run_test(name)
    if not result["ok"]:
        shutil.rmtree(dest)
        build_index()
        return {"ok": False, "error": "test failed; skill rejected", "test": result}
    return {"ok": True, "path": str(dest)}


def deprecate(name: str) -> dict:
    s = get(name)
    if not s:
        return {"ok": False, "error": f"unknown skill: {name}"}
    md = s.path / "SKILL.md"
    text = md.read_text()
    if "deprecated:" not in text:
        text = text.replace("---\n", "---\ndeprecated: true\n", 1)
        md.write_text(text)
    build_index()
    return {"ok": True, "name": name}
