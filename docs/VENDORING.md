# Vendoring upstream skill libraries

Goal: `git pull` gets new and improved skills from the best public libraries
without us maintaining them -- while keeping a review gate and a trust boundary
between our code and theirs.

## Mechanism: pinned git submodules under vendor/

- Each upstream is a submodule in `vendor/<name>`, pinned to a SHA. A plain
  `git pull` + `git submodule update --init` reproduces the exact reviewed
  state on any machine.
- `scripts/update-vendors.sh` bumps all vendors to upstream HEAD, reindexes,
  runs our own skills' tests, and shows what changed. You review, then commit
  the new pins. Updates are explicit, never silent.
- `taps.yaml` lists vendor roots AFTER our own roots: on a name collision,
  core (then company overlays) always wins.

## Chosen upstreams

| Submodule | Upstream | Why | License |
|---|---|---|---|
| vendor/anthropic-skills | anthropics/skills | Official; document skills (docx/pdf/pptx/xlsx) + technical skills | Apache 2.0 (doc skills source-available) |
| vendor/superpowers-skills | obra/superpowers-skills | Best community dev-methodology skills (community-editable) | see repo |
| vendor/business-skills | alirezarezvani/claude-skills | Broadest business-ops pack found (345 skills: finance, compliance, marketing) | see repo |

Deliberately not vendored: ECC (config framework, not a skills corpus),
ClawHub/skillsmp (unvetted crawls), awesome-* lists (indexes, not libraries).

## Trust policy

- Vendor skills are third-party content. Instruction-only skills (markdown, no
  scripts) are low risk and searchable/inspectable like ours.
- Vendor skills WITH scripts are untrusted code: `search_library` labels every
  hit with its `source`; treat non-core sources accordingly. Run vendor
  scripts only in the Docker-backed runner (or read them and reimplement as a
  core skill). Never grant vendor scripts credentials.
- Review the update diff before committing new pins -- a compromised upstream
  is a supply-chain vector by design of this whole mechanism.

## Update flow

```
scripts/update-vendors.sh   # fetch + bump + reindex + test + show diff
git add vendor .gitmodules && git commit -m "chore: bump vendor skill pins"
```

## LiteLLM tier wiring (DeepSeek + Kimi keys)

When the keys exist, add to the LiteLLM proxy config (model ids to verify
against each provider's current docs at wiring time):

```yaml
model_list:
  # tier1-mechanical: cheapest adequate executor, high volume
  - model_name: tier1-mechanical
    litellm_params:
      model: openai/qwen3.6-35b-a3b        # existing Salad endpoint (incumbent)
      api_base: <existing salad base>
  - model_name: tier1-mechanical
    litellm_params:
      model: deepseek/deepseek-v4-flash    # VERIFY id; $0.09/$0.18 per MTok
      api_key: os.environ/DEEPSEEK_API_KEY
  # tier2-agentic: mid-difficulty autonomous work
  - model_name: tier2-agentic
    litellm_params:
      model: moonshot/kimi-k3              # VERIFY id
      api_key: os.environ/MOONSHOT_API_KEY
  - model_name: tier2-agentic
    litellm_params:
      model: openai/glm-5.2                # via z.ai OpenAI-compatible; VERIFY
      api_key: os.environ/ZAI_API_KEY
  # tier3-frontier: judgment / authoring overflow beyond Max limits
  - model_name: tier3-frontier
    litellm_params:
      model: anthropic/claude-opus-5
      api_key: os.environ/ANTHROPIC_API_KEY
router_settings:
  routing_strategy: simple-shuffle          # within-tier load balance
```

Key storage: 1Password items (op:// references), injected into the proxy's
env at deploy -- same pattern as existing secrets. Multiple entries under one
model_name = LiteLLM load-balances within the tier; callers only ever name
the tier.

## Roadmap

1. Librarian cron: nightly pass dedups core-vs-vendor overlap (prefer vendor
   for generic, core for anything we had to modify), smoke-tests core skills,
   flags vendor skills whose upstream changed materially.
2. Company overlays (dealright/skills, varangian/skills) as additional taps.
3. Optional: promote-from-vendor helper that copies a vendor skill into core
   for local modification (records upstream provenance in frontmatter).
