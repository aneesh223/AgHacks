#!/bin/bash
# AgHacks (BiteCount Auto) prerequisite check for the Mac.
# Run from the repo root: bash setup.sh
# Checks for Xcode command line tools, Arduino CLI, Python 3.11+,
# node, ffmpeg, and git. Prints what is missing with install hints.
# Exit code 0 means everything is present; 1 means something is missing.

MISSING=0

say_ok()   { echo "OK: $1"; }
say_miss() { echo "MISSING: $1 -- $2"; MISSING=1; }

# Xcode command line tools
if xcode-select -p >/dev/null 2>&1; then
  say_ok "Xcode command line tools ($(xcode-select -p))"
else
  say_miss "Xcode command line tools" "run: xcode-select --install"
fi

# Arduino CLI
if command -v arduino-cli >/dev/null 2>&1; then
  say_ok "Arduino CLI ($(arduino-cli version 2>/dev/null | head -n 1))"
else
  say_miss "Arduino CLI" "run: brew install arduino-cli (needs Homebrew: https://brew.sh)"
fi

# Python 3.11+
if command -v python3 >/dev/null 2>&1; then
  PYVER=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)
  PYMAJOR=$(python3 -c 'import sys; print(sys.version_info[0])' 2>/dev/null)
  PYMINOR=$(python3 -c 'import sys; print(sys.version_info[1])' 2>/dev/null)
  if [ "$PYMAJOR" -gt 3 ] 2>/dev/null || { [ "$PYMAJOR" -eq 3 ] && [ "$PYMINOR" -ge 11 ]; } 2>/dev/null; then
    say_ok "Python $PYVER"
  else
    say_miss "Python 3.11+ (found $PYVER)" "run: brew install python@3.12"
  fi
else
  say_miss "Python 3.11+" "run: brew install python@3.12"
fi

# node
if command -v node >/dev/null 2>&1; then
  say_ok "node ($(node --version 2>/dev/null))"
else
  say_miss "node" "run: brew install node"
fi

# ffmpeg
if command -v ffmpeg >/dev/null 2>&1; then
  say_ok "ffmpeg ($(ffmpeg -version 2>/dev/null | head -n 1))"
else
  say_miss "ffmpeg" "run: brew install ffmpeg"
fi

# git
if command -v git >/dev/null 2>&1; then
  say_ok "git ($(git --version 2>/dev/null))"
else
  say_miss "git" "run: xcode-select --install (ships git) or brew install git"
fi

echo ""
if [ "$MISSING" -eq 0 ]; then
  echo "All prerequisites present. Next: see docs/local-tools.md."
  exit 0
else
  echo "Some prerequisites are missing. Install the items above, then re-run: bash setup.sh"
  exit 1
fi
