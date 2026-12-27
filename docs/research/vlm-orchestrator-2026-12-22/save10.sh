#!/bin/bash
# Commit and push one finished set: bash save10.sh <results folder>. One at a time (lock); a failed push is caught up by the next one.
cd "$(dirname "$0")"
( flock 9
  git add $1 $1.log
  git commit -qm "Retry option: results $1

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01D9UJC7ccB1DkmttX22WvsP" -- $1 $1.log
  git push -q origin HEAD:claude/upbeat-cray-58zfyl ) 9> "$(git rev-parse --absolute-git-dir)/save10.lock" > /dev/null 2>&1
exit 0
