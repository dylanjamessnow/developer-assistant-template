# skills-core

Personal, cross-company library of agent skills: executable scripts + SKILL.md
instructions, retrieval-first. The library is the product; models are swappable
executors.

## The loop

1. **Library-first.** Before doing work, the agent calls `search_library`.
2. **Write-on-miss.** No hit: do the task normally.
3. **Crystallize-on-success.** Distill the completed task into a parameterized
   script + SKILL.md + test, and `register_skill` it. Registration is gated on
   the test passing.
4. **Librarian pass** (cron, cheap model): dedup near-identicals, merge
   specifics into parameterized generals, run smoke tests, deprecate breakage.

Economics: a frontier model authors a script once; a cheap model (or no model)
executes it forever. Script execution is ~0 tokens.

## Layout

```
skills/<name>/SKILL.md        # frontmatter (name, description, tags) + usage
skills/<name>/scripts/main.py # entrypoint; args in, stdout out, exit 0/1
skills/<name>/test.py         # smoke test; exit 0 = pass (doubles as health check)
lib/skills_lib.py             # index (SQLite FTS5), search, run, register
lib/cli.py                    # skills index|search|show|run|test
mcp/server.py                 # FastMCP wrapper: 5 meta-tools
taps.yaml                     # skill roots: this repo + per-company overlays
```

## Design rules

- **Meta-tools, not one-tool-per-script.** The MCP server exposes
  `search_library`, `inspect_skill`, `run_script`, `register_skill`,
  `deprecate_skill`. Thousands of skills never touch model context; only
  search hits do.
- **Descriptions are the retrieval index.** One line, verb-first, says when to
  use it, not how it works. Bad descriptions = invisible skills.
- **Scripts are stdlib-first.** Declare any third-party deps in SKILL.md
  frontmatter (`deps:`). Prefer none.
- **No secrets in skills, ever.** Scripts take credentials from environment
  variables; SKILL.md documents which ones. Reference 1Password items as
  `op://` paths in docs only.
- **Company-specific skills go in company overlays**, not here. This repo is
  the generic core. Overlays are extra roots in `taps.yaml` (e.g. a `skills/`
  dir inside the dealright repo). Search unions all roots; core wins name
  collisions unless the overlay is listed first.
- Follows the agentskills.io SKILL.md convention: portable to Claude Code,
  Hermes Agent, Cursor, Codex CLI unmodified.

## Wiring

Claude Code (`.mcp.json` in any project, or `~/.claude.json` for global):

```json
{
  "mcpServers": {
    "skills": {
      "command": "python3",
      "args": ["/Users/dylansnow/Work/skills-core/mcp/server.py"]
    }
  }
}
```

Requires `pip install fastmcp` for the MCP server. The CLI (`python3 lib/cli.py`)
has zero dependencies.

Harness rule to add to CLAUDE.md / system prompt:

> Before writing a script or doing mechanical multi-step work, call
> `search_library` first. If a skill covers it, `run_script`. If not, do the
> task, then distill it into a skill and `register_skill` with a passing test.

## Security

- `run_script` executes with a timeout, cwd-isolated to the skill directory.
  For untrusted or imported skills, run the whole MCP server inside Docker.
- Vet anything imported from public hubs (skillsmp et al. are unvetted crawls).
- Registration runs the submitted test before accepting; that is a correctness
  gate, not a security gate.
