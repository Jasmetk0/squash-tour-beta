#!/bin/sh
# Compose the candidate "less memory without the C++ module" (CP-074).
#
#     sh tools/gen2_phase2/compose_python_memory.sh NEW_FOLDER [switch]
#
#   (nothing)  on plain buuk 18059f227
#   switch     on top of the candidate "fast change of the Branch, Fork and Restore" (CP-067)
# SHARED_FIELD_SETS of the profile `fast` also works in Python. No new switch, no change of stored data.
# It works in a new worktree, changes no branch and ends with an error if a tree differs.
# Needs: git fetch origin buuk
set -eu
case "$#:${2:-}" in 1:|2:switch) ;; *) sed -n '2,11p' "$0"; exit 2;; esac
SETS=$(cd "$(dirname "$0")" && pwd)
if [ "$#" = 2 ]; then
    sh "$SETS/compose_branch_switch.sh" "$1" >/dev/null
    expected=d08d6c00e02008b7fe0ac8e807942d61076531d3
else
    git worktree add --quiet --detach "$1" 18059f227caa99467b5bb76c3fd728f2d42ea30a
    expected=88490b57b95403c41eb10344230333e8b64fbfbb
fi
cd "$1"
git apply --index --whitespace=error "$SETS/patches/field_sets_without_module.diff"
git commit --quiet --no-verify -m "Gen II: shared field sets without the C++ module"
found=$(git rev-parse 'HEAD^{tree}')
[ "$found" = "$expected" ] || { echo "tree $found, expected $expected" >&2; exit 1; }
echo "$found"
