#!/usr/bin/env bash
# Run only against lab worktrees. Never point at a user database.
set -euo pipefail
test "$#" -eq 2 || { echo "Usage: bash verify.sh OLD_TREE NEW_TREE" >&2; exit 2; }
lab=$(cd "$(dirname "$0")" && pwd)
old=$(cd "$1" && pwd)
new=$(cd "$2" && pwd)
check_tree() {
    test "$(git -C "$1" rev-parse 'HEAD^{tree}')" = "$2"
    git -C "$1" diff --exit-code HEAD -- src tests
}
check_tree "$old" 4d525c7340fb668dc8612d7b87796d6d4d8f361e
check_tree "$new" 19a9306610f40dbaebf8d6573d5b82e42c23a774
work=$(mktemp -d)
echo "Private outputs: $work"
export PYTHONHASHSEED=0 SQUASH_COMPILED_CANONICAL=off BETA_ENGINE_MATCH_WORKERS=0
# The new test helper is also the driver for the old engine. Only one src is on the path.
run() {
    local engine=$1 script=$2
    shift 2
    (cd "$engine" && PYTHONPATH="$engine/src:$new" python "$lab/$script.py" "$@")
}
export SQUASH_GEN2_NATIVE=0 SQUASH_GEN2_PROFILE=off SQUASH_GEN2_CPP_CANONICAL=off
run "$old" transfer produce "$work/legacy" old
run "$new" transfer produce "$work/current" new
run "$new" control create "$work/no-target"
export PYTHONHASHSEED=13
run "$old" control consume "$work/no-target"
run "$old" transfer reject "$work/current" "$work/rejected"
for reader in 0 1; do
    export SQUASH_GEN2_SAVED_READER=$reader
    if [[ $reader == 1 ]]; then
        (cd "$new" && python -I tools/build_gen2_canonical.py --check)
        export SQUASH_GEN2_NATIVE=1 SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_CPP_CANONICAL=verify
        export PYTHONHASHSEED=21
    fi
    echo "Saved reader $reader, profile $SQUASH_GEN2_PROFILE, canonical $SQUASH_GEN2_CPP_CANONICAL"
    for input in legacy current; do
        run "$new" transfer consume "$work/$input" "$work/$input-$reader"
    done
done
