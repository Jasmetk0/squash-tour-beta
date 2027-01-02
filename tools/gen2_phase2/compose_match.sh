#!/bin/sh
# Compose the candidates "cheaper match", "arithmetic of sport-rng.v3" and "helper processes" on buuk 18059f227.
#
#     sh tools/gen2_phase2/compose_match.sh NEW_FOLDER core|v3math|helpers|all [switch]
#
#   core     the cheaper Python match core (CP-M01, CP-M02), for every career
#   v3math   the compiled sport-math.v3 for every C++17 compiler (CP-012). Only careers with sport-rng.v3 use it,
#            and neither the app nor the command line can create one yet. Needs a new build of the C++ module:
#            python -I tools/build_gen2_canonical.py --replace
#   helpers  the fixes of helper processes and of the arithmetic of closed history (CP-F01, CP-F02)
#   switch   on top of the candidate "fast change of the Branch, Fork and Restore" (CP-067) instead of plain buuk
# No set needs another one. It works in a new worktree, changes no branch and ends with an error if a tree differs.
# Needs: git fetch origin buuk
set -eu
case "${2:-}:${3:-}" in core:|v3math:|helpers:|all:|core:switch|v3math:switch|helpers:switch|all:switch) ;;
*) sed -n '2,15p' "$0"; exit 2;; esac
SETS=$(cd "$(dirname "$0")" && pwd)
HELPERS=helper_fixes.diff
if [ "${3:-}" = switch ]; then
    sh "$SETS/compose_branch_switch.sh" "$1" >/dev/null
    HELPERS=helper_fixes.on_branch_switch.diff # the same lines, other neighbours in closed_seasons.py
else
    git worktree add --quiet --detach "$1" 18059f227caa99467b5bb76c3fd728f2d42ea30a
fi
cd "$1"
add() { # patch, subject
    git apply --index --whitespace=error "$SETS/patches/$1"
    git commit --quiet --no-verify -m "$2"
}
case $2 in v3math|all) add native_sport_math.diff "Gen II: compiled sport-math.v3 in every C++17 build";; esac
case $2 in core|all) add match_core.diff "Gen II: cheaper Python match core";; esac
case $2 in helpers|all) add $HELPERS "Gen II: helper processes use the career's arithmetic and never block a stop";; esac
case "$2:${3:-}" in
    core:) expected=f79565c9119ab78c552f2bff8435def83d42239b ;;
    v3math:) expected=c8ffc7a9cc028fb75b67f09deb1f6c078556718a ;;
    helpers:) expected=ac935967535e67ec93ce9fca18ba5c6eae40460f ;;
    all:) expected=19aed68047d24d867cd9ade2a937e730fe6c914d ;;
    core:switch) expected=26880765858dbbb09fc0d9f3a02860f2785e629e ;;
    v3math:switch) expected=da954c60da8e58913174b7b247d2950525c00372 ;;
    helpers:switch) expected=8a9307c4cc657294ef20047c54ce19075a39e5a7 ;;
    all:switch) expected=57857da244784163e0f5c8413c6aaff0512ceebc ;;
esac
found=$(git rev-parse 'HEAD^{tree}')
[ "$found" = "$expected" ] || { echo "tree $found, expected $expected" >&2; exit 1; }
echo "$found"
