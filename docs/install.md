# Install SMBF

SMBF is a skill for any AI agent that can run a shell command, plus an optional stdio MCP server. The basic mode needs
Python 3.11 or newer, no packages, no accounts and **no keys**. Everything below is read-only: nothing is posted,
nothing logs in, and no installer edits an agent's config file itself (with `--mcp` they run the agent CLI's own `mcp add`
command, which writes that agent's MCP setting).

## One command

| OS | Command |
|---|---|
| macOS, Linux | `curl -fsSL https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.sh | sh` |
| Windows (PowerShell) | `irm https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.ps1 | iex` |
| Any OS with [uv](https://docs.astral.sh/uv/) | `uvx --from "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall" smbf doctor` (runs the CLI and the MCP server without a checkout) |

The scripts put the repository in `~/.smbf/app`, copy the skill folder into the skills folder of every agent they find
(`--agent claude|codex|cursor|gemini|copilot|devin|all` picks yours, `--project` installs into the current project), and
check that the engine starts. Add `--mcp` (`-Mcp` on Windows) to also create a private virtualenv with the MCP SDK and
register the server with the Claude Code and Codex CLIs when they are installed. `--dry-run` (`-DryRun`) prints every step
without doing it. To pass options through a pipe: `curl -fsSL <url>/install.sh | sh -s -- --agent claude --mcp`.

Two safety options. `--ref <tag-or-branch>` (`-Ref`) fetches that tag instead of the moving `main` branch; pin a release tag
once there is one. `--dir DIR` (`-Dir`) is checked before anything is replaced: it must be an absolute path without `..`, not a
root folder, not your home folder or a parent of it, inside your home folder (`--force` / `-Force` allows another place), not a
link, and either new, empty or an existing SMBF install; a source folder inside it, or containing it, is refused. Whatever else is
in the folder, the installer refuses to replace it. Everything is fetched from this repository: SMBF is not published on PyPI
(the `smbf` name there belongs to someone else), so the `uvx` and `pip` forms below name the git URL, and `--mcp` installs only the
MCP SDK (`mcp`) from PyPI into the private virtualenv.

## By agent

"Tested here" means we ran it on this repository (see Tests below). "Per vendor docs" means the location or the config
format was taken from the vendor's current documentation and not exercised end to end.

| Agent | Skill (instructions) | MCP server | Status |
|---|---|---|---|
| Claude Code | `/plugin marketplace add GameOwerMedia/social-media-bullshit-firewall`, then `/plugin install smbf@social-media-bullshit-firewall`; or the install script; or copy `skills/social-media-bullshit-firewall` to `~/.claude/skills/` | `claude mcp add smbf -- uvx --from "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall" smbf mcp` | script (CI: Linux and Windows) and server tested here; plugin commands per vendor docs |
| Codex CLI | `~/.agents/skills/` (script `--agent codex`); also reads `AGENTS.md` | `codex mcp add smbf -- uvx --from "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall" smbf mcp` | script dry run tested here; MCP command per vendor docs |
| Cursor | `.cursor/skills/`, `.agents/skills/`, `AGENTS.md` and `.cursor/rules/smbf.mdc` (in this repository) | [Add to Cursor](https://cursor.com/en/install-mcp?name=smbf&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLWZyb20iLCJzbWJmW21jcF0gQCBnaXQraHR0cHM6Ly9naXRodWIuY29tL0dhbWVPd2VyTWVkaWEvc29jaWFsLW1lZGlhLWJ1bGxzaGl0LWZpcmV3YWxsIiwic21iZiIsIm1jcCJdfQ%3D%3D) or the JSON below | link format per vendor docs |
| Gemini CLI | `gemini extensions install https://github.com/GameOwerMedia/social-media-bullshit-firewall` (reads `gemini-extension.json` and `GEMINI.md`), or `~/.gemini/skills/` | JSON below | script dry run tested here; extension per vendor docs |
| GitHub Copilot | `.github/skills/`, `.github/copilot-instructions.md` and `AGENTS.md` (in this repository) | VS Code: [Install in VS Code](https://insiders.vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522smbf%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--from%2522%252C%2522smbf%255Bmcp%255D%2520%2540%2520git%252Bhttps%253A%252F%252Fgithub.com%252FGameOwerMedia%252Fsocial-media-bullshit-firewall%2522%252C%2522smbf%2522%252C%2522mcp%2522%255D%257D) or the JSON below | link format per vendor docs |
| Windsurf | `.windsurf/rules/smbf.md` and `AGENTS.md` (in this repository) | JSON below | per vendor docs |
| Devin | `.devin/skills/` or `~/.config/devin/skills/`; also reads `AGENTS.md` | JSON below | per vendor docs |
| Claude Desktop | (none: MCP only) | JSON below | per vendor docs |
| Any other agent | run `python skills/social-media-bullshit-firewall/scripts/smbf.py check "<url>"` and follow `AGENTS.md` | `smbf mcp` over stdio | tested here |

## MCP server configuration

The server is `smbf mcp` (stdio). The zero-install form uses `uvx`; if you ran `install.sh --mcp`, replace the command by
`~/.smbf/venv/bin/python` and the args by `["~/.smbf/app/skills/social-media-bullshit-firewall/scripts/smbf.py", "mcp"]`
(use absolute paths; on Windows `%USERPROFILE%\.smbf\venv\Scripts\python.exe`).

Claude Desktop (`claude_desktop_config.json`), Cursor (`.cursor/mcp.json` or `~/.cursor/mcp.json`), Gemini CLI
(`~/.gemini/settings.json`), Windsurf (`~/.codeium/windsurf/mcp_config.json`) and Devin (`.devin/mcp_config.json`):

```json
{
  "mcpServers": {
    "smbf": { "command": "uvx", "args": ["--from", "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall", "smbf", "mcp"] }
  }
}
```

VS Code (`.vscode/mcp.json`):

```json
{
  "servers": {
    "smbf": { "type": "stdio", "command": "uvx", "args": ["--from", "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall", "smbf", "mcp"] }
  }
}
```

Codex CLI (`~/.codex/config.toml`):

```toml
[mcp_servers.smbf]
command = "uvx"
args = ["--from", "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall", "smbf", "mcp"]
```

Tools (all read-only): `extract_claims`, `analyze_signals`, `validate_report`, `render_report`, `check_post`,
`analyze_media`, `teardown_video`, `influencer_rating`, `judge_pack`, `cross_exam`, `research_start`, `research_plan`,
`research_results`, `research_fetch`, `research_read`, `research_evidence`, `research_gaps`, `research_next_round`, `gate`,
`gate_judge_pack`, `read_public`, `analyze_module` (one optional module on text you pass in; offline, no file path). There is no MCP tool for the one-name account check (`smbf.py handle`), for the third-party
reader proxy or for a tool location: those are command-line only. A research run lives under `$SMBF_HOME/research/<name>`; the
research tools take the name, never a path (only `analyze_media` and `teardown_video` take a local file path; see SECURITY.md). Through `uvx` the optional video teardown reports
`SKIPPED` because the vendored engine ships with the checkout, not with the package; use the install script for it. `check_post` has no stealth argument: stealth over MCP needs `SMBF_STEALTH=1` in the
server's own environment.
ChatGPT connects only to remote MCP servers over HTTPS, so the local stdio server cannot be added directly (untested).

## Second judge for the double check (any agent)

`cross-exam` asks two judges from **two different model families**. A judge is the host agent itself (it answers
`judge-pack` and declares its own family), a saved answer from another model, or a model configured from the
environment. Keys are read from the environment only; they are never written to a report, a log or a prompt.

| Variable | Meaning |
|---|---|
| `SMBF_JUDGE_A`, `SMBF_JUDGE_B` | `provider:model`. Providers: `anthropic`, `openai`, `google` (or `gemini`), `xai`, `aimlapi`, `local` (or `ollama`, `lmstudio`) |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` (or `GOOGLE_API_KEY`), `XAI_API_KEY`, `AIMLAPI_KEY` (or `AIML_API_KEY`), `SMBF_LOCAL_API_KEY` (only if your local server wants one) | keys, from the environment only |
| `SMBF_LOCAL_BASE_URL` | OpenAI-compatible server for `local`; default `http://localhost:11434/v1` (Ollama). Plain http only on localhost |
| `SMBF_AIMLAPI_BASE_URL` | default `https://api.aimlapi.com/v1` |
| `SMBF_JUDGE_A_FAMILY`, `SMBF_JUDGE_B_FAMILY` | declare the family of a model whose name does not reveal it (for a gateway or local model) |

The gate: **VERIFIED** only when two judges answered and their families differ. Both judges from the same family gives
**SINGLE_FAMILY**; a missing, unknown-family or failed judge gives **UNVERIFIED**. In both cases nothing is compared, the
report prints "NOT DOUBLE-VERIFIED" with the reason, and `double_verification` is false. `smbf.py doctor` shows which judges are
configured (never the keys).

## Optional tools and where SMBF looks for them

The engine itself needs only Python 3.11+. Optional tools (maigret, exiftool, c2patool, ffmpeg, the stealth and teardown venvs)
are never installed by SMBF and are found through environment variables, never through a path written into the code:

- one variable per tool, for example `SMBF_MAIGRET`, `SMBF_EXIFTOOL`, `SMBF_STEALTH_PYTHON`, `SMBF_TEARDOWN_PYTHON`;
- or one folder for all of them, `SMBF_TOOLS_DIR`, with the layout in [docs/osint-tools.md](osint-tools.md#where-smbf-looks-for-tools);
- or put the executables on `PATH`.

`smbf.py doctor` shows which tools were found. A missing tool only skips its own step.

## Check the install

```bash
python skills/social-media-bullshit-firewall/scripts/smbf.py doctor        # engine, optional tools, judges
python skills/social-media-bullshit-firewall/scripts/smbf.py mcp --list    # tool names, no MCP SDK needed
python -m pytest -q                                                         # offline; includes a real stdio MCP smoke test when the SDK is present
```

## Tests

`tests/test_mcp_stdio.py` starts the server, lists the tools and calls one over stdio. The CI job `install` runs
`install.sh` on Linux and `install.ps1` on Windows against the checkout (`--source`), then runs the installed engine; the
install tests also run both installers against a temporary home folder with dangerous `--dir` values. macOS is not tested in CI.
Attribution: the option layout of the installers and the cross-examination design follow the sibling AIBF; see NOTICE.md.
