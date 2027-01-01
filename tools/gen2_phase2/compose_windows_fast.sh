#!/bin/sh
# Compose the candidate "fast profile as the default of the packaged Windows application" on buuk ecdf78ffa.
#
#     sh tools/gen2_phase2/compose_windows_fast.sh NEW_FOLDER [workflow]
#
# 1. the code and tests of stream W, exactly the tree that passed on Windows in CP-008 of #2485
# 2. the user's guide and the measurements of #2450, documentation only
# 3. only with "workflow": windows-preview.yml tests the plain default of the application. Needs its own approval.
# It replaces #2450 and W-safe, do not combine them. It changes no branch and ends with an error if a tree differs.
# Needs: git fetch origin buuk review/phase2-W-windows claude/project-thread-326ldy
set -eu
case "$#${2:-}" in 1|2workflow) ;; *) sed -n '2,11p' "$0"; exit 2;; esac
SETS=$(cd "$(dirname "$0")" && pwd)
git worktree add --quiet --detach "$1" ecdf78ffa25f32352c27218dd91f1fd3f3369db0
cd "$1"
tree() {
    found=$(git rev-parse 'HEAD^{tree}')
    [ "$found" = "$2" ] || { echo "$1: tree $found, expected $2" >&2; exit 1; }
    echo "$1: $found"
}
step() { # name, expected tree; the patch comes from the standard input
    git apply --index --whitespace=error
    git commit --quiet --no-verify -m "Windows fast: $1"
    tree "$1" "$2"
}
git diff --binary HEAD 8b198cb51dd08baa30decfe704d99e75d2a2db17 |
    step "code of stream W" 8677337f4309c28390f090730e4bd06f2a20c79f
step "guide" 1517a7e6e6e0dbe8f668325e078d3010f3f37c1c < "$SETS/patches/windows_fast_docs.diff"
[ "${2:-}" != workflow ] ||
    step "workflow" 132903d993dbc2f822ea815be4cbe1b3b983711f < "$SETS/patches/windows_fast_workflow.diff"
