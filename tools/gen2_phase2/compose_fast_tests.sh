#!/bin/sh
# Compose the test-only candidate "the tests also pass with the profile fast" (CP-076).
#
#     sh tools/gen2_phase2/compose_fast_tests.sh NEW_FOLDER [switch]
#
#   (nothing)  on plain buuk 18059f227
#   switch     on top of the candidate "fast change of the Branch, Fork and Restore" (CP-067)
# Only files below tests/. It works in a new worktree, changes no branch and ends with an error if a tree differs.
# Needs: git fetch origin buuk
set -eu
case "$#:${2:-}" in 1:|2:switch) ;; *) sed -n '2,10p' "$0"; exit 2;; esac
SETS=$(cd "$(dirname "$0")" && pwd)
if [ "$#" = 2 ]; then
    sh "$SETS/compose_branch_switch.sh" "$1" >/dev/null
    expected=b3b72fec8e363f9b631dc930c196569bc7074139
else
    git worktree add --quiet --detach "$1" 18059f227caa99467b5bb76c3fd728f2d42ea30a
    expected=25b708e486f0baa3a2fafe230268974d9ca8c7ad
fi
cd "$1"
git apply --index --whitespace=error "$SETS/patches/tests_with_fast.diff"
git commit --quiet --no-verify -m "Gen II: the tests also pass with the profile fast"
found=$(git rev-parse 'HEAD^{tree}')
[ "$found" = "$expected" ] || { echo "tree $found, expected $expected" >&2; exit 1; }
echo "$found"
