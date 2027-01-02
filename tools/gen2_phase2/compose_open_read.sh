#!/bin/sh
# Compose the candidate "first open and reading of finished tournaments" on top of the candidate CP-067.
#
#     sh tools/gen2_phase2/compose_open_read.sh NEW_FOLDER [1|2|3]
#
# Three layers, each usable without the later ones (3, all, is the default):
#   1 open_read       CP-034 no helper processes for a history with few matches,
#                     CP-058 one finished tournament of the active window without the others
#   2 archived_read   CP-044 a tournament finished long ago, without unpacking the others of its weeks
#   3 small_memory    CP-045 readers validate one match after the other and need 640 MiB
# No new switch, no change of stored data. Left out on purpose: HELD_WEEKS, PREVIEW_AHEAD, the match
# core, the helper fixes, Replay. Layer 1 alone also applies to buuk 18059f227 (tree bcc68e35e).
# It changes no branch and ends with an error if a tree differs.
# Needs: git fetch origin buuk
set -eu
LAYERS=${2:-3}
case "$#$LAYERS" in [12][123]) ;; *) sed -n '2,15p' "$0"; exit 2;; esac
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
layer 1 open_read cd3d394fc304c7ae491ecd484f10c3fdbb6fbc1a
layer 2 archived_read 420e1fb5ecd70cc1f0c0616c40a8ec8efeeeee4b
layer 3 small_memory fe1124f5eb66d22985d577fc3b373590c84f949f
