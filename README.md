# agent-brain

A Claude Code plugin that gives every project a **brain**: the project's current state and
task board, loaded automatically at the start of every session in any of the project's
folders, so new sessions and tasks continue where the last one stopped.

This repo is a **plugin marketplace**: install only the plugins you want. Nothing else
(MCP servers included) is installed with `agent-brain`. Each project's brain lives in its own
folder, `<project root>/.agent-brain/`, on the machine where the project lives.

| Plugin | What it adds | Needs |
|---|---|---|
| `agent-brain` | Project brain (state + board at session start), `/handoff`, `/onboard-project`, always-on rules | Python 3 |
| `super-agent` | `/super-agent` skill + `super-agent` worker agent; uses the brain when the project has one | nothing else |
| `jira` | MCP servers `jira-onprem` + `jira-portfolio` | `uv`, Jira URL + PAT |
| `redmine` | MCP server `redmine` | `uv`, Redmine URL + API key |
| `nexus` | MCP server `nexus` | `uv`, Nexus URL + user + password |
| `onboarding-video` | Skill that builds narrated onboarding and release videos (MP4) | `ffmpeg`, `node`, Chrome, the `archify` skill; Linux |
| `film` | `/film` skill: nine steps and rules for animated story films, with three stops for the owner's yes | nothing else; made for Viral Studio, usable without it |

## Install on a machine

```bash
gh auth login                                    # once, if this repo is private
```
In Claude Code:
```
/plugin marketplace add codeshelter/agent-brain
/plugin install agent-brain@agent-brain          # core
/plugin install super-agent@agent-brain          # optional, each line on its own
/plugin install jira@agent-brain                 # optional
/plugin install redmine@agent-brain              # optional
/plugin install nexus@agent-brain                # optional
/plugin install onboarding-video@agent-brain     # optional
/plugin install film@agent-brain                 # optional
```
Or run `/plugin`, open the `agent-brain` marketplace and tick the ones you want.
Restart Claude Code after installing.

**Upgrading from 0.5.x or earlier:** the MCP servers and `/super-agent` were part of
`agent-brain`; from 0.6.0 they are separate plugins. After updating, install the ones you
used and configure their credentials again. MCP tool names change from
`mcp__plugin_agent-brain_<server>__*` to `mcp__plugin_<plugin>_<server>__*`, so update any
permission allow-list entries that name them.

## Use

| Situation | Do |
|---|---|
| Project already has a brain | Just start Claude Code in any of its folders. The state and board load automatically. |
| Existing project, no brain yet | `/onboard-project <name>`: finds its folders and history, creates the brain, consolidates state and cards, shows it for review. |
| Brand-new project | `/onboard-project <name>` and give the goal + first steps. |
| End of meaningful work | `/handoff`: updates state and cards, saves to the brain's local git. |
| Multi-step task that should run without you checking every step | `/super-agent` (plugin `super-agent`): writes the check first, loops on evidence, splits independent parts into parallel `super-agent` workers, gates each change by how hard it is to undo, and saves lessons as `[LAYER]`-tagged Standing rules (they load at the next session start); `[GATE]` rules list what a project cannot undo. |

## MCP plugins (Jira, Redmine, Nexus)

Each MCP plugin declares its servers in its own `plugins/<plugin>/.claude-plugin/plugin.json`
(not a `.mcp.json`, so the repo folder is not read as a project MCP config). Tools appear as
`mcp__plugin_<plugin>_<server>__<tool>`.

| Plugin | Server | Source | Needs |
|---|---|---|---|
| `jira` | `jira-onprem` | PyPI `mcp-atlassian` (via `uvx`) | Jira URL + PAT |
| `jira` | `jira-portfolio` | `plugins/jira/mcp/jira_portfolio_mcp.py` (Advanced Roadmaps / Portfolio) | same Jira URL + PAT |
| `redmine` | `redmine` | `plugins/redmine/mcp/redmine_mcp.py` | Redmine URL + API key |
| `nexus` | `nexus` | `plugins/nexus/mcp/nexus_mcp.py` + `mcp/nexus/` (Nexus 3 REST, ~90 tools) | Nexus URL + user + password |

Credentials are plugin settings, never files: run `/plugin configure <plugin>`, e.g.
`/plugin configure jira` (secrets go to the OS keychain). Requires `uv`/`uvx` on PATH. TLS verification is on;
`*_CA_BUNDLE` / `*_SSL_VERIFY` env overrides exist in the sources for exceptional cases.

## A project brain (`<project root>/.agent-brain/`)

| File | Purpose |
|---|---|
| `project.json` | id and title |
| `STATE.md` | Snapshot of "now" (rewritten, not a log). Max 120 KB with per-section caps; only Now / Blocked / Next up / Standing rules load at session start. |
| `cards/NNN-*.md` | One task card each: status, kind, jira, body, dated log |
| `BOARD.md` | Kanban view generated from the cards (loaded into sessions) |
| `BOARD.html` | Same board as one self-contained HTML5 page for Chrome/Edge: columns by status, search, kind filters, click a card for its body and log. Offline, no external resources. `brain.py board-open` opens it. |
| `aliases.json` | Optional `<alias>` → real host map, shown at session start |
| `.git/` | Local-only history (`brain.py history`); never pushed by the tool |

A folder uses the nearest `.agent-brain` found walking up. **Only trusted brains are loaded**
(`~/.claude/agent-brain-trusted.json`, outside any repo): `init` and `link` trust the brain they
create; a brain that arrives some other way (e.g. inside a cloned repo) is ignored until you
review it and run `brain.py trust <path>`. `check`/`save` refuse secrets (tokens, keys,
passwords) in STATE.md and cards. Folders outside the root get a
pointer file via `brain.py link <folder> <root>/.agent-brain`. `init` adds `/.agent-brain/`
to the project repo's `.git/info/exclude`; commit it to the project repo only if you choose to.

## Repo contents

The repo root holds only `.claude-plugin/marketplace.json` (lists all five plugins) and this
README. Every plugin has its own folder `plugins/<name>/` with its own `.claude-plugin/plugin.json`.

Core plugin, `plugins/agent-brain/`:

| Path | What |
|---|---|
| `hooks/hooks.json` | SessionStart: injects the always-on rules, and the project's brain if there is one |
| `skills/handoff`, `skills/onboard-project` | The two brain workflows |
| `rules/karpathy-guidelines.md` | Always on in every session |
| `rules/git-commits.md` | Always on: pure human commit/merge/PR messages, **no AI footer anywhere** |
| `rules/jira.md` | Rule book for creating, commenting on and closing Jira issues |
| `rules/enduser-guide.md` | Rule book for customer-facing guides (listed at session start) |
| `templates/STATE.md` | Section skeleton for a new brain |
| `tools/brain.py` | `where, init, link, trust, session-start, check, save, history, board, board-open, card-new, card-status, card-note, seed-cards, check-repo` (stdlib only) |
| `tools/board_html.py` | Renders BOARD.html (stdlib only) |
| `tools/commit-msg` | Git hook that rejects AI/agent footers; copy into any repo's `.git/hooks/` |
| `tools/pre-commit` | `check-repo`: blocks project data, internal hosts/IPs and secrets in this repo |

Other plugins:

| Path | What |
|---|---|
| `plugins/super-agent/` | `skills/super-agent` + `agents/super-agent.md`: harness / loop / graph / learning protocol and its worker node |
| `plugins/film/` | `skills/film`: working order and stops, with references for story and facts, picture and sound, anime style, check and delivery |
| `plugins/jira/mcp/`, `plugins/redmine/mcp/`, `plugins/nexus/mcp/` | Source of each MCP server |

Working on this repo: `cp plugins/agent-brain/tools/pre-commit .git/hooks/pre-commit` (leak scan of
the whole repo) and `cp plugins/agent-brain/tools/commit-msg .git/hooks/commit-msg` (footer guard).
