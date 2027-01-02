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
    expected=81f58d86836a1f79a9a4bea1afdded9744c7be0b
else
    git worktree add --quiet --detach "$1" 18059f227caa99467b5bb76c3fd728f2d42ea30a
    expected=e35a6f7018d15b5417b254e87af66d6c8ef777a7
fi
cd "$1"
git apply --index --whitespace=error "$SETS/patches/field_sets_without_module.diff"
git commit --quiet --no-verify -m "Gen II: shared field sets without the C++ module"
found=$(git rev-parse 'HEAD^{tree}')
[ "$found" = "$expected" ] || { echo "tree $found, expected $expected" >&2; exit 1; }
echo "$found"
