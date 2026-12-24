#!/bin/bash
# Milestone 5: while drive_m5.py runs, commit and push runs/ every 10 minutes (CLAUDE.md: no more than about ten
# minutes of unsaved state). Commits runs/ only; if git is busy or the push fails, the next round tries again.
# Usage: nohup setsid bash save_m5_runs.sh > /tmp/save_m5_runs.log 2>&1 < /dev/null &
cd "$(dirname "$0")" || exit 1
BR=claude/upbeat-cray-58zfyl
save() {
  [ "$(git branch --show-current)" = "$BR" ] || { echo "not on $BR: not saving"; return; }
  git add runs && ! git diff --cached --quiet -- runs && git commit -q -m "M5 runs: autosave $(date -u +%FT%H:%MZ)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01D9UJC7ccB1DkmttX22WvsP" -- runs
  git push -q origin "$BR" && echo "$(date -u +%T) saved $(git rev-parse --short HEAD)"
}
while pgrep -f drive_m5.py > /dev/null; do save; sleep 600; done
save
