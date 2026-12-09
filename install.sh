#!/bin/sh
# SMBF installer for macOS and Linux. No keys, no sudo, no network beyond fetching this repository.
#
#   curl -fsSL https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.sh | sh
#   sh install.sh [--agent auto|all|claude|codex|cursor|gemini|copilot|devin] [--project] [--mcp] [--dir DIR] [--source PATH] [--dry-run]
#
# What it does: puts the repository in ~/.smbf/app, copies the skill folder into the skills folder of each agent it
# finds (or the ones you name), and checks that the engine starts. With --mcp it also makes a private virtualenv with
# the optional MCP SDK and registers the stdio server with the Claude Code and Codex CLIs when they are installed.
# It never edits an agent's config file, never asks for a key, and never runs anything from the post it checks.
# The option layout follows the sibling AIBF; see NOTICE.md.
set -eu

REPO_URL="${SMBF_REPO_URL:-https://github.com/GameOwerMedia/social-media-bullshit-firewall}"
APP="${SMBF_APP:-$HOME/.smbf/app}"
AGENT=auto SOURCE="" MCP=0 DRY=0 PROJECT=0
SKILL=social-media-bullshit-firewall

say() { printf '%s\n' "$*"; }
die() { printf 'smbf install: %s\n' "$*" >&2; exit 1; }
run() { if [ "$DRY" = 1 ]; then say "  would run: $*"; else "$@"; fi; }

while [ $# -gt 0 ]; do
  case "$1" in
    --agent) [ $# -ge 2 ] || die "--agent needs a value"; AGENT="$2"; shift 2 ;;
    --dir) [ $# -ge 2 ] || die "--dir needs a value"; APP="$2"; shift 2 ;;
    --source) [ $# -ge 2 ] || die "--source needs a folder"; SOURCE="$2"; shift 2 ;;
    --project) PROJECT=1; shift ;;
    --mcp) MCP=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n '2,13p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown option: $1 (try --help)" ;;
  esac
done
case "$AGENT" in auto|all|claude|codex|cursor|gemini|copilot|devin) ;; *) die "unknown agent: $AGENT" ;; esac

PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
[ -n "$PY" ] || die "Python 3.11 or newer is required (python3 --version)"

# 1. the repository
say "SMBF: repository -> $APP"
if [ -n "$SOURCE" ]; then
  [ -f "$SOURCE/skills/$SKILL/SKILL.md" ] || die "--source is not an SMBF checkout: $SOURCE"
  if [ "$DRY" = 0 ]; then
    rm -rf "$APP"; mkdir -p "$APP"
    (cd "$SOURCE" && tar -cf - --exclude=.git --exclude=__pycache__ --exclude=.pytest_cache .) | (cd "$APP" && tar -xf -)
  else say "  would copy $SOURCE to $APP"; fi
elif command -v git >/dev/null 2>&1; then
  if [ -d "$APP/.git" ]; then run git -C "$APP" pull --ff-only --quiet
  else run rm -rf "$APP"; run mkdir -p "$(dirname "$APP")"; run git clone --depth 1 --quiet "$REPO_URL" "$APP"; fi
elif command -v curl >/dev/null 2>&1 && command -v tar >/dev/null 2>&1; then
  run rm -rf "$APP"; run mkdir -p "$APP"
  if [ "$DRY" = 0 ]; then curl -fsSL "$REPO_URL/archive/refs/heads/main.tar.gz" | tar -xz -C "$APP" --strip-components=1; else say "  would download $REPO_URL/archive/refs/heads/main.tar.gz"; fi
else die "need git, or curl and tar, to fetch the repository"; fi
SRC="$APP/skills/$SKILL"
[ "$DRY" = 1 ] || [ -f "$SRC/SKILL.md" ] || die "the skill folder is missing in $APP"

# 2. the skill folder, per agent (user level; with --project, in the current directory)
base() { if [ "$PROJECT" = 1 ]; then printf '%s' "$PWD"; else printf '%s' "$HOME"; fi; }
skills_dir() {
  case "$1" in
    claude) printf '%s/.claude/skills' "$(base)" ;;
    codex|generic) printf '%s/.agents/skills' "$(base)" ;;
    cursor) printf '%s/.cursor/skills' "$(base)" ;;
    gemini) printf '%s/.gemini/skills' "$(base)" ;;
    copilot) if [ "$PROJECT" = 1 ]; then printf '%s/.github/skills' "$PWD"; else printf '%s/.copilot/skills' "$HOME"; fi ;;
    devin) if [ "$PROJECT" = 1 ]; then printf '%s/.devin/skills' "$PWD"; else printf '%s/.config/devin/skills' "$HOME"; fi ;;
  esac
}
present() {
  case "$1" in
    claude) [ -d "$HOME/.claude" ] ;; codex) [ -d "$HOME/.codex" ] ;; cursor) [ -d "$HOME/.cursor" ] ;;
    gemini) [ -d "$HOME/.gemini" ] ;; copilot) [ -d "$HOME/.copilot" ] ;; devin) [ -d "$HOME/.config/devin" ] ;;
  esac
}
case "$AGENT" in
  all) TARGETS="claude codex cursor gemini copilot devin" ;;
  auto) TARGETS=""; for a in claude codex cursor gemini copilot devin; do present "$a" && TARGETS="$TARGETS $a"; done
        [ -n "$TARGETS" ] || { TARGETS="generic"; say "SMBF: no agent folder found; using the shared ~/.agents/skills (Codex, Cursor, Gemini CLI and Devin read it)"; } ;;
  *) TARGETS="$AGENT" ;;
esac
DONE=""
for a in $TARGETS; do
  d="$(skills_dir "$a")"
  case " $DONE " in *" $d "*) continue ;; esac
  DONE="$DONE $d"
  say "SMBF: skill ($a) -> $d/$SKILL"
  run mkdir -p "$d"; run rm -rf "$d/$SKILL"; run cp -R "$SRC" "$d/$SKILL"
done

# 3. check the engine
if [ "$DRY" = 0 ]; then
  "$PY" "$SRC/scripts/smbf.py" --version >/dev/null || die "the engine did not start"
  say "SMBF: engine ok ($("$PY" "$SRC/scripts/smbf.py" --version))"
fi

# 4. optional MCP server
SERVER_PY="$PY"
if [ "$MCP" = 1 ]; then
  VENV="${SMBF_VENV:-$HOME/.smbf/venv}"
  say "SMBF: MCP SDK in a private virtualenv -> $VENV"
  run "$PY" -m venv "$VENV"; run "$VENV/bin/python" -m pip install --quiet "mcp>=1.2"
  SERVER_PY="$VENV/bin/python"
  if command -v claude >/dev/null 2>&1; then run claude mcp add smbf -- "$SERVER_PY" "$SRC/scripts/smbf.py" mcp; fi
  if command -v codex >/dev/null 2>&1; then run codex mcp add smbf -- "$SERVER_PY" "$SRC/scripts/smbf.py" mcp; fi
  if [ "$DRY" = 0 ]; then "$SERVER_PY" "$SRC/scripts/smbf.py" mcp --list >/dev/null && say "SMBF: MCP tools ok"; fi
fi

say ""
say "SMBF is installed. Try:  $PY \"$SRC/scripts/smbf.py\" check --offline --text \"Unemployment rose to 12% in November.\""
say "MCP server command:     $SERVER_PY \"$SRC/scripts/smbf.py\" mcp   (needs the MCP SDK; rerun with --mcp)"
say "Optional second judge:   export SMBF_JUDGE_A=anthropic:<model> SMBF_JUDGE_B=openai:<model> (keys from your environment only)"
