#!/bin/bash
# Wrapper: runs sync_sources.rb with the Ruby that has the xcodeproj gem
# (installed with CocoaPods through Homebrew on this Mac).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
POD_HOME="$(ls -d /opt/homebrew/Cellar/cocoapods/*/libexec 2>/dev/null | tail -1 || true)"
if [ -n "$POD_HOME" ]; then
  RUBY_BIN="$(head -1 "$POD_HOME/bin/xcodeproj" | sed 's/^#!//')"
  GEM_HOME="$POD_HOME" exec "$RUBY_BIN" "$HERE/sync_sources.rb" "$@"
fi
exec ruby "$HERE/sync_sources.rb" "$@"
