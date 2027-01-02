#!/bin/sh
# Compose the candidate "less waiting between the steps of play" on top of the candidate CP-067 (CP-073).
#
#     sh tools/gen2_phase2/compose_smooth_play.sh NEW_FOLDER [1|2|3]
#
# Three layers, each usable without the later ones (3, all, is the default):
#   1 page_state     the page after a step reuses what the step has just proven (CP-033, CP-035)
#   2 play_helpers   the helper processes play on while the user reads a Preview (CP-052), stay beside a full
#                    parent, and end when they stand still inside a message
#   3 save_ahead     the finished round is compressed before the Save asks for it (CP-057), equal bytes
# No new switch, no change of stored data. Left out on purpose: HELD_WEEKS, PREVIEW_AHEAD, the match core,
# first opening and reading (compose_open_read.sh), Replay. It works in a new worktree, changes no branch
# and ends with an error if a tree differs.
# Needs: git fetch origin buuk
set -eu
LAYERS=${2:-3}
case "$#$LAYERS" in [12][123]) ;; *) sed -n '2,16p' "$0"; exit 2;; esac
SETS=$(cd "$(dirname "$0")" && pwd)
sh "$SETS/compose_branch_switch.sh" "$1" >/dev/null
cd "$1"
layer() { # number, patch, expected tree
    [ "$LAYERS" -ge "$1" ] || return 0
    git apply --index --whitespace=error "$SETS/patches/$2.diff"
    git commit --quiet --no-verify -m "Gen II: $2"
    found=$(git rev-parse 'HEAD^{tree}')
    [ "$found" = "$3" ] || { echo "$2: tree $found, expected $3" >&2; exit 1; }
    echo "$2: $found"
}
layer 1 page_state 1da264e0cacf3f20dfed6b463824f380a0fbe027
layer 2 play_helpers 729aa5bc65654c71e6baa390dd991a2098e9ba86
layer 3 save_ahead 7ba209157938ff08c2a85e6024dc88297376266f
