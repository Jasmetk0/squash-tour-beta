#!/bin/sh
# Compose all separate candidates of CP-067 to CP-076 on buuk 18059f227, in the order in which they can be merged.
#
#     sh tools/gen2_phase2/compose_candidates.sh NEW_FOLDER
#
# One commit and one checked tree for each. Every set is the same as in its own script:
#   branch_switch              compose_branch_switch.sh   CP-067, CP-072
#   tests_with_fast            compose_fast_tests.sh      CP-076, only tests
#   open_read .. small_memory  compose_open_read.sh 3     CP-069
#   page_state .. save_ahead   compose_smooth_play.sh     CP-073
#   field_sets_without_module  compose_python_memory.sh   CP-074
#   helper_fixes, match_core   compose_match.sh           CP-070
#   replay                     compose_replay.sh          CP-071
#   public_scores              compose_open_read.sh 4     CP-075, needs archived_read
# helper_fixes and replay meet other neighbouring lines here, so they have a variant *.in_sequence.diff with the
# same changed production lines; the test of helper_fixes also switches off the limit for few matches of open_read.
# Left out: native_sport_math (no career that the app can create uses it), HELD_WEEKS, PREVIEW_AHEAD.
# The C++ source does not change, a built module of buuk stays valid.
# It works in a new worktree, changes no branch and ends with an error if a tree differs.
# Needs: git fetch origin buuk
set -eu
[ $# -eq 1 ] || { sed -n '2,20p' "$0"; exit 2; }
SETS=$(cd "$(dirname "$0")" && pwd)/patches
git worktree add --quiet --detach "$1" 18059f227caa99467b5bb76c3fd728f2d42ea30a
cd "$1"
add() { # patch, expected tree
    git apply --index --whitespace=error "$SETS/$1.diff"
    git commit --quiet --no-verify -m "Gen II: $1"
    found=$(git rev-parse 'HEAD^{tree}')
    [ "$found" = "$2" ] || { echo "$1: tree $found, expected $2" >&2; exit 1; }
    echo "$1: $found"
}
add branch_switch 88e14191de20849ef1e70b646b6f8e7794197a23
add tests_with_fast b3b72fec8e363f9b631dc930c196569bc7074139
add open_read e2d16646ece1918eb9ece739537d6a2851d17c14
add archived_read a97596403412bb40c97f28a347740c95c098ee07
add small_memory 432c46eb4b2489d0c768da4f944a9a112babe31d
add page_state ab0f0912e310ad55f7931bfe2e8273233104c3d6
add play_helpers 0d6a7be939dd5681fd3fd278572ca7d4f429affc
add save_ahead da29621004e337fa01e446286ea0ff389b32b586
add field_sets_without_module c117bb3374c523078a581df9b46c294c65b9cf1e
add helper_fixes.in_sequence e35cb8d82a04030e7de6d25c3151ec6ff84d6198
add match_core 8056ffa7720dda4ccb2c2c3b7553258ae92ce354
add replay.in_sequence 7aa27a31663442e045850ca9e6f3865f6d5ba605
add public_scores c9f6992c7ceec9b4ce2df2e1fa9062b7f27598b9
