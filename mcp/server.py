"""MCP server exposing the skills library as five meta-tools.

Run:  python3 mcp/server.py          (requires: pip install fastmcp)

Claude Code .mcp.json entry:
  {"mcpServers": {"skills": {"command": "python3",
    "args": ["/Users/dylansnow/Work/skills-core/mcp/server.py"]}}}
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
import skills_lib as lib  # noqa: E402

try:
    from fastmcp import FastMCP
except ImportError:
    sys.exit("fastmcp not installed: pip install fastmcp")

mcp = FastMCP(
    "skills",
    instructions=(
        "Personal script/skill library. ALWAYS call search_library before "
        "writing a script or doing mechanical multi-step work. On a hit, "
        "inspect_skill then run_script. On a miss, do the task, then distill "
        "it into a skill and register_skill it (registration requires a "
        "passing test)."
    ),
)


@mcp.tool
def search_library(query: str, limit: int = 8) -> list[dict]:
    """Search the skill library by task description. Call this FIRST before
    writing any script. Returns name, one-line description, tags per hit."""
    return lib.search(query, limit)


@mcp.tool
def inspect_skill(name: str) -> dict:
    """Read a skill's SKILL.md (usage, args, env vars) and its script source.
    Call before run_script when unsure about arguments."""
    return lib.inspect(name) or {"error": f"unknown skill: {name}"}


@mcp.tool
def run_script(name: str, args: list[str] = [], timeout: int = 120) -> dict:
    """Execute a skill's entrypoint with CLI args. Returns ok/stdout/stderr.
    Scripts read credentials from environment variables, never from args."""
    return lib.run(name, args, timeout)


@mcp.tool
def register_skill(name: str, skill_md: str, script: str, test: str) -> dict:
    """Register a new skill (kebab-case name). skill_md needs frontmatter with
    a one-line verb-first description written for retrieval. The submitted
    test.py is executed; the skill is rejected unless it exits 0."""
    return lib.register(name, skill_md, script, test)


@mcp.tool
def deprecate_skill(name: str) -> dict:
    """Mark a skill deprecated (broken/superseded). It leaves the index but
    stays on disk for the librarian pass to repair or delete."""
    return lib.deprecate(name)


if __name__ == "__main__":
    lib.build_index()
    mcp.run()
