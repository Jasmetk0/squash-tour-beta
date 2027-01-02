#!/bin/sh
# Compose the candidate "safe Replay" alone, on buuk 18059f227 or on the candidate for Branch, Fork and Restore.
#
#     sh tools/gen2_phase2/compose_replay.sh NEW_FOLDER [BASE]
#
# BASE is 18059f227 (default) or a commit with the tree b389ed185 of compose_branch_switch.sh.
# CP-035 (finished tournaments are digested once, every match is still compared completely at every
# use), CP-036 (memory of the audit, last repair of kept awards) and CP-038 (live play keeps its speed).
# Left out on purpose: the faster C++ reading of CP-039 (patches/replay_cpp.diff, needs a new build of
# the module), the match core, Branch, Fork and Restore, Portable and both options.
# It changes no branch and ends with an error if the tree differs.
# Needs: git fetch origin buuk
set -eu
[ $# -ge 1 ] && [ $# -le 2 ] || { sed -n '2,12p' "$0"; exit 2; }
SETS=$(cd "$(dirname "$0")" && pwd)
git worktree add --quiet --detach "$1" "${2:-18059f227caa99467b5bb76c3fd728f2d42ea30a}"
cd "$1"
case "$(git rev-parse 'HEAD^{tree}')" in
    132903d993dbc2f822ea815be4cbe1b3b983711f) expected=864dca18d8956b8bca985614bb5f3fcac8663edc ;;
    b389ed1854e3e1b677bafef06280c549d6a14667) expected=6db90708c2c702a36780715565de7f289b2fd2b3 ;;
    *) echo "unknown base tree" >&2; exit 1 ;;
esac
git apply --index --whitespace=error "$SETS/patches/replay.diff"
git commit --quiet --no-verify -m "Gen II: safe Replay of long careers"
found=$(git rev-parse 'HEAD^{tree}')
[ "$found" = "$expected" ] || { echo "tree $found, expected $expected" >&2; exit 1; }
echo "$found"
