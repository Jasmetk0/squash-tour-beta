#!/bin/sh
# Compose the candidate "fast change of the Branch, Fork and Restore" on buuk 18059f227.
#
#     sh tools/gen2_phase2/compose_branch_switch.sh NEW_FOLDER
#
# The page part of C1 (CP-027) and all of C2 (CP-029) in the form of the integration branch I1, with the
# three repairs of the integrator (4c97bca0b, 7f0372609, d13d754f4), and one of its review: a load releases
# the events outside its own window before it decodes. Left out on purpose: the C++ arithmetic
# and the capacity test of C1, the match core, the helper fixes, Replay, Portable and both options.
# It changes no branch and ends with an error if the tree differs.
# Needs: git fetch origin buuk
set -eu
[ $# -eq 1 ] || { sed -n '2,11p' "$0"; exit 2; }
SETS=$(cd "$(dirname "$0")" && pwd)
git worktree add --quiet --detach "$1" 18059f227caa99467b5bb76c3fd728f2d42ea30a
cd "$1"
git apply --index --whitespace=error "$SETS/patches/branch_switch.diff"
git commit --quiet --no-verify -m "Gen II: fast change of the Branch, Fork and Restore"
found=$(git rev-parse 'HEAD^{tree}')
expected=88e14191de20849ef1e70b646b6f8e7794197a23
[ "$found" = "$expected" ] || { echo "tree $found, expected $expected" >&2; exit 1; }
echo "$found"
