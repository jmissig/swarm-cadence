# swarm-cadence

`swarm-cadence` is a command-line tool for preserving and querying a private
local copy of your Foursquare Swarm check-in history on macOS and Linux.

The tool works with agents including OpenClaw, ChatGPT, Claude, and Dots to
answer questions grounded in that history. The repository also includes agent
skills, with installation options below.

Use it to answer things like:

- “What coffee shops have I actually been to in Redwood City?”
- “When did I last go to this place?”
- “Which lunch spots have lots of history but no recent visits?”
- “Show me the evidence behind this place suggestion.”

The tool preserves raw source data locally, imports it into a rebuildable SQLite
DB, and exposes descriptive evidence queries. It does not write to Swarm, rate
places, infer favorites, or make recommendations by itself.

## Install

### Command-Line Tool

Building requires Swift 6.2 or newer. The CLI has been tested on macOS and some
flavors of Linux; macOS 13 or newer is supported. See the
[verification notes](docs/linux-portability.md) for details.

```bash
make install
swarm-cadence --version
```

That installs `swarm-cadence` to `~/bin/swarm-cadence` by default. If
`~/bin` is not already on your `PATH`, add it first.

To install elsewhere:

```bash
sudo make install PREFIX="/usr/local"
```

For development, use `make build` and `make test`. See
[docs/operations-and-query-semantics.md](docs/operations-and-query-semantics.md)
for deeper operator notes.

### Agent Skills

Install the repository's skill for OpenClaw (the default), Codex, or Claude
Code:

```bash
make install-skill
make install-skill SKILL_TARGET=codex
make install-skill SKILL_TARGET=claude
```

The [skill](skills/swarm-cadence/SKILL.md) is the same for every account.
`swarm-cadence source status --format json` lists configured labels. When
there are several, use `--account LABEL` for queries and writes.

To map people to labels, create the optional, gitignored
`skills/swarm-cadence/context.local.md` before installing. For example:

```markdown
- Sam → `blue`
- Lee → `red`
- For “my visits”, use the verified speaker's account. Ask if unclear.
```

Keep credentials and check-ins out. Mappings don't grant access. Maintain
the file in your checkout and run `make install-skill` to copy it. An
installed-only file is preserved. If the copies differ, reconcile them
before reinstalling; the installer won't overwrite either. To change a
mapping immediately, edit the installed file too.

With no private file, the older `ACCOUNTS="blue red"` and
`ACCOUNTS="single-account"` options can still seed an installed context.
They don't configure the CLI or select a default.

The default destinations are:

- OpenClaw: `$OPENCLAW_HOME/skills/swarm-cadence`, with `OPENCLAW_HOME`
  defaulting to `~/.openclaw`
- Codex: `$CODEX_HOME/skills/swarm-cadence`, with `CODEX_HOME` defaulting to
  `~/.codex`
- Claude Code: `$CLAUDE_CONFIG_DIR/skills/swarm-cadence`, with
  `CLAUDE_CONFIG_DIR` defaulting to `~/.claude`

Set the corresponding home/config variable to install elsewhere. `SKILLS_DIR`
can also override the final skills directory directly.

## First Run

Connecting a Swarm account for the first time requires a Foursquare developer
project. Sign in to the
[Foursquare Developer Console](https://docs.foursquare.com/developer/docs/developer-console-get-started),
create a developer account if needed, accept the developer terms, and create or
select a project. The interactive login then guides you through setting its
redirect URI, pasting the Client ID and Client Secret, opening the printed
authorization URL, and copying the returned authorization code back into the
terminal. The CLI exchanges that code and stores the resulting access token
locally.

This tool currently uses Foursquare's legacy v2 API for personal check-in
history.

Create or update account auth interactively:

```bash
swarm-cadence auth login --account default
swarm-cadence auth status --account default
```

Interactive terminals can guide missing auth values. Non-TTY input,
`--non-interactive`, and its `--no-input` alias never prompt; provide
`--account` and complete one-shot credential options instead. For scripting,
`--format json` also disables prompts.

Then check local readiness without touching credentials, raw payloads, SQLite
rows, or the network:

```bash
swarm-cadence source status
```

Account labels are explicit (`default`, `partner`, or another configured label).
There is no silent account blending.

## A Few Useful Things

Pull in recent check-ins, then check the local evidence coverage:

```bash
swarm-cadence ingest --account default --adapter v2
swarm-cadence db stats --account default
```

Ask what places the local history supports:

```bash
swarm-cadence query venues --account default --area peninsula --category "Coffee Shop"
swarm-cadence query visits --account default --venue-id <venue-id>
```

Compare broad history with recent activity:

```bash
swarm-cadence query compare --account default --baseline-from 2024-01-01 --recent-from 2026-01-01
```

Import and audit commands, cadence/lapse rollups, source probes, and evidence
packet details are documented in
[docs/operations-and-query-semantics.md](docs/operations-and-query-semantics.md).

## How to Think About the Evidence

`swarm-cadence` reports visits and descriptive patterns; it does not decide
whether you liked a place or recommend where to go next.

Place wording stays literal. “In San Mateo” uses factual Foursquare locality
fields, while “near San Carlos” and named areas use configured geography that
may include nearby cities. Venue names and identities can also reflect later
Foursquare renames or merges rather than the exact historical label.

Annotations let you attach human-known caveats—such as a closure or former
name—without changing the preserved source evidence.

## Local Data

Foundation selects the platform's application support directory, and the tool
appends `swarm-cadence`:

- macOS: `~/Library/Application Support/swarm-cadence`
- Linux: `$XDG_DATA_HOME/swarm-cadence`, or `~/.local/share/swarm-cadence` by default

Config and credentials stay in `config.json` under that app root; account data
lives in `accounts/<account>/`. Set `SWARM_CADENCE_APP_SUPPORT_DIR` to override
the entire app root. Explicit `--config`, `--db`, `--raw-dir`, and `--out` options
still take precedence for their respective files/directories.

Raw responses are preserved, and the SQLite database can be rebuilt from them
and from file imports. Existing macOS paths do not change; files are not moved
automatically.

## Related Docs

- [docs/operations-and-query-semantics.md](docs/operations-and-query-semantics.md) — detailed commands, query semantics, geography, and venue-identity caveats
- [docs/source-probe-setup.md](docs/source-probe-setup.md) — source setup, v2/historysearch probes, and schema notes
- [docs/pattern-intelligence-proposal.md](docs/pattern-intelligence-proposal.md) — boundary between evidence substrate and Robut-composed Almanac/Guide work
- [docs/pattern-boundary-and-corrections.md](docs/pattern-boundary-and-corrections.md) — annotations/corrections guidance and tool-boundary notes

---

Made with OpenClaw and Codex.
