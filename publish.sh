#!/usr/bin/env bash
# Publish this project to a new GitHub repository and push the current branch.
#
# Usage:
#   ./publish.sh            # public repository
#   ./publish.sh private    # private repository
#
# Requires either the GitHub CLI (`gh`, recommended) or a manually created
# empty repository plus a configured credential (see below).
set -euo pipefail
cd "$(dirname "$0")"

VISIBILITY="${1:-public}"
case "$VISIBILITY" in
  public|private) ;;
  *) echo "Usage: $0 [public|private]" >&2; exit 2 ;;
esac

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Not a git repository — run 'git init' first." >&2
  exit 1
fi

if command -v gh >/dev/null 2>&1; then
  echo "Creating ${VISIBILITY} repository 'jarvis-local' via GitHub CLI…"
  gh repo create "jarvis-local" "--${VISIBILITY}" --source=. --remote=origin --push
  echo
  echo "Pushed. Clone with:"
  echo "  git clone https://github.com/$(gh api user --jq .login)/jarvis-local.git"
  exit 0
fi

REMOTE_URL=""
if git remote get-url origin >/dev/null 2>&1; then
  REMOTE_URL="$(git remote get-url origin)"
fi
if [ -n "$REMOTE_URL" ]; then
  echo "Origin already configured: ${REMOTE_URL}"
  git push -u origin HEAD
  exit 0
fi

cat <<'MSG'
The GitHub CLI (gh) is not installed, so I cannot create the repository for you.

Two options:

1. Install gh (https://cli.github.com) and rerun ./publish.sh [public|private].

2. Create an empty repository in the GitHub web UI (no README or .gitignore),
   then run:

     git remote add origin git@github.com:<your-name>/jarvis-local.git
     git push -u origin main

   Using SSH requires a key added to your GitHub account; otherwise use
   https://github.com/<your-name>/jarvis-local.git as the remote URL.
MSG
