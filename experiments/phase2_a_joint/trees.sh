#!/usr/bin/env bash
# Read and verify CP-020 and test deltas using an isolated Git index. No branch or checkout changes.
set -euo pipefail
test "$#" -le 1 || { echo "Usage: bash trees.sh [w52-legacy.patch]" >&2; exit 2; }
lab=$(cd "$(dirname "$0")" && pwd)
base=ecdf78ffa25f32352c27218dd91f1fd3f3369db0
joint=19a9306610f40dbaebf8d6573d5b82e42c23a774
export GIT_INDEX_FILE=$(mktemp -d)/index
export LC_ALL=C
verify() {
    local expected=$1 other from
    test "$(git write-tree)" = "$expected"
    git diff --cached --check "$base"
    git diff --cached --exit-code "$joint" -- . ':!web/scripts/gen2-managed-browser.mjs' \
        ':!tests/api/test_gen2_managed_saved_seats.py' ':!tests/api/test_gen2_managed_w52_legacy.py' \
        ':!tests/api/test_gen2_managed_w52_portable.py'
    echo "tree $expected"
    git diff --cached --shortstat "$base"
    git diff --cached --binary "$base" | sha256sum
    # W-safe and D are independent. If available, check applicability without applying.
    for other in 083d5f7071c07ca988d4169605db6bb616bc1fb7 6aac0ff4e8aecd65120bf678c9f34e57ffd91a55; do
        if ! git cat-file -e "$other^{commit}" 2>/dev/null; then
            echo "not checked (object absent) $other"
            continue
        fi
        from=$(git merge-base "$base" "$other")
        test -z "$(comm -12 <(git diff --cached --name-only "$base" | sort) \
                            <(git diff --name-only "$from" "$other" | sort))"
        git diff --binary "$from" "$other" | git apply --cached --check
        test "$(git write-tree)" = "$expected"
        echo "no path overlap, applies separately $other"
    done
}
apply_tests() {
    git apply --cached --whitespace=error "$lab"/fork-browser.patch "$lab"/saved-full.patch
}
git read-tree "$joint"
verify "$joint"
apply_tests
verify 05067b1d4a0e297e8c4d417d98f86f6229ca79df
if [[ $# == 1 ]]; then
    test "$(sha256sum < "$1" | cut -d ' ' -f1)" = 8ecda1d6fdb71e1c40e001d6d7f5dc5e27c0cebdbaf92fe0826afce3bd0e79b7
    git apply --cached --whitespace=error "$1"
    verify eb583d077e2b7de6bccdd6b5a617b2e258738fe1
    git read-tree "$joint"
    git apply --cached --whitespace=error "$1"
    test "$(git write-tree)" = 6c9b3093848018c4c1d9e9c12d7ac1a4f60a0edb
    apply_tests
    test "$(git write-tree)" = eb583d077e2b7de6bccdd6b5a617b2e258738fe1
fi
