#!/bin/sh
# SMBF installer for macOS and Linux. No keys, no sudo, no network beyond fetching this repository.
#
#   curl -fsSL https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.sh | sh
#   sh install.sh [--agent auto|all|claude|codex|cursor|gemini|copilot|devin] [--project] [--mcp] [--dir DIR] [--source PATH]
#                 [--ref TAG_OR_BRANCH] [--force] [--dry-run]
#
# What it does: puts the repository in ~/.smbf/app (a fresh git clone, or the checkout you give with --source), copies the
# skill folder into the skills folder of each agent it finds (or the ones you name), and checks that the engine starts.
# With --mcp it also makes a private virtualenv, installs the optional MCP SDK from PyPI into it (pip, the one network
# step besides fetching this repository) and runs the Claude Code and Codex CLIs' own "mcp add" command when they are
# installed; that command writes the agent's MCP setting, this script never edits an agent's config file itself.
# It never asks for a key and never runs anything from the post it checks.
# --ref pins what is fetched (a release tag instead of the moving main branch). --dir is checked before anything is
# removed: it must be absolute, inside your home folder (--force allows another place), not your home folder, not a
# parent of --source, and either new, empty, or an existing SMBF install.
# The option layout follows the sibling AIBF; see NOTICE.md.
set -eu

REPO_URL="${SMBF_REPO_URL:-https://github.com/GameOwerMedia/social-media-bullshit-firewall}"
APP="${SMBF_APP:-$HOME/.smbf/app}"
AGENT=auto SOURCE="" MCP=0 DRY=0 PROJECT=0 FORCE=0 REF=main
say() { printf '%s\n' "$*"; }
die() { printf 'smbf install: %s\n' "$*" >&2; exit 1; }
run() { if [ "$DRY" = 1 ]; then say "  would run: $*"; else "$@"; fi; }

while [ $# -gt 0 ]; do
  case "$1" in
    --agent) [ $# -ge 2 ] || die "--agent needs a value"; AGENT="$2"; shift 2 ;;
    --dir) [ $# -ge 2 ] || die "--dir needs a value"; APP="$2"; shift 2 ;;
    --source) [ $# -ge 2 ] || die "--source needs a folder"; SOURCE="$2"; shift 2 ;;
    --ref) [ $# -ge 2 ] || die "--ref needs a tag or branch"; REF="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --project) PROJECT=1; shift ;;
    --mcp) MCP=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n '2,19p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown option: $1 (try --help)" ;;
  esac
done
case "$AGENT" in auto|all|claude|codex|cursor|gemini|copilot|devin) ;; *) die "unknown agent: $AGENT" ;; esac
case "$REF" in ""|-*|*[!A-Za-z0-9._/-]*) die "--ref must be a tag or branch name (letters, digits, . _ - /)" ;; esac
SKILL=social-media-bullshit-firewall

# --dir is validated before anything is removed or written (the folder is replaced on every install)
phys() { # absolute physical path of $1 (its parent folder must exist, else the text is returned unchanged)
  _d=$(dirname -- "$1"); _b=$(basename -- "$1")
  if [ -d "$_d" ]; then printf '%s/%s' "$(cd "$_d" && pwd -P)" "$_b"; else printf '%s' "$1"; fi
}
check_app_dir() {
  a=$(printf '%s' "$APP" | sed 's:/*$::')
  [ -n "$a" ] || die "--dir (or SMBF_APP) is empty or the root folder: refusing"
  case "$a" in /*) ;; *) die "--dir must be an absolute path, got: $APP" ;; esac
  case "$a/" in */../*|*/./*) die "--dir must not contain . or .. parts: $APP" ;; esac
  [ -n "${HOME:-}" ] && [ -d "$HOME" ] || die "HOME is not set to a folder"
  h=$(cd "$HOME" && pwd -P)
  a=$(phys "$a"); a=$(printf '%s' "$a" | sed 's:/*$::')
  [ -n "$a" ] || die "--dir resolves to the root folder: refusing"
  [ "$a" != "$h" ] || die "--dir is your home folder: refusing (it would be replaced). Choose a new folder, for example $h/.smbf/app"
  case "$h/" in "$a/"*) die "--dir ($a) contains your home folder: refusing" ;; esac
  if [ "$FORCE" = 0 ]; then case "$a/" in "$h/"*) ;; *) die "--dir ($a) is outside your home folder; add --force if you really mean it" ;; esac; fi
  [ ! -L "$a" ] || die "--dir ($a) is a symbolic link: refusing"
  if [ -e "$a" ]; then
    [ -d "$a" ] || die "--dir ($a) exists and is not a folder"
    if [ -n "$(ls -A "$a" 2>/dev/null)" ] && [ ! -f "$a/skills/$SKILL/SKILL.md" ]; then
      die "--dir ($a) is not empty and is not an SMBF install: refusing to replace it. Choose a new or empty folder"
    fi
  fi
  if [ -n "$SOURCE" ] && [ -d "$SOURCE" ]; then
    sp=$(cd "$SOURCE" && pwd -P)
    case "$sp/" in "$a/"*) die "--source ($sp) is inside --dir ($a): the source would be deleted first" ;; esac
    case "$a/" in "$sp/"*) die "--dir ($a) is inside --source ($sp): refusing" ;; esac
  fi
  APP="$a"
}
check_app_dir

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
  if [ -d "$APP/.git" ]; then
    if [ "$REF" = main ]; then run git -C "$APP" pull --ff-only --quiet
    else run git -C "$APP" fetch --depth 1 --quiet origin "$REF"; run git -C "$APP" checkout --quiet FETCH_HEAD; fi
  else run rm -rf "$APP"; run mkdir -p "$(dirname "$APP")"; run git clone --depth 1 --quiet --branch "$REF" "$REPO_URL" "$APP"; fi
elif command -v curl >/dev/null 2>&1 && command -v tar >/dev/null 2>&1; then
  run rm -rf "$APP"; run mkdir -p "$APP"
  if [ "$DRY" = 0 ]; then curl -fsSL "$REPO_URL/archive/$REF.tar.gz" | tar -xz -C "$APP" --strip-components=1; else say "  would download $REPO_URL/archive/$REF.tar.gz"; fi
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
  # the module rule packs (scripts/rules/*.json) travel with the scripts: check they arrived, and that the modules start
  for a in $TARGETS; do
    d="$(skills_dir "$a")"
    [ -f "$d/$SKILL/scripts/rules/money-claims.json" ] || die "the rule packs did not arrive in $d/$SKILL/scripts/rules"
  done
  "$PY" "$SRC/scripts/smbf.py" modules --json >/dev/null || die "the modules did not start"
  say "SMBF: modules ok (rule packs installed)"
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
