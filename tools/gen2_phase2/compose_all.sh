#!/bin/sh
# Compose every finished set of #2480 on the integration branch I1, in a new worktree.
#
#     sh tools/gen2_phase2/compose_all.sh NEW_FOLDER [held] [ahead]
#
# Two options that stay switched off can be added on top:
#   held   CP-051, SQUASH_GEN2_HELD_WEEKS
#   ahead  CP-052 to CP-056, SQUASH_GEN2_PREVIEW_AHEAD
# Needs both branches: git fetch origin coord/phase2-I-integration claude/project-thread-326ldy
# It ends with an error if a set does not apply or if a tree differs from the tested one.
# It changes no branch. Remove the result with: git worktree remove --force NEW_FOLDER
set -eu
case "${2:-} ${3:-}" in " "|"held "|"ahead "|"held ahead") ;; *) sed -n '2,13p' "$0"; exit 2;; esac
[ $# -ge 1 ] || { sed -n '2,13p' "$0"; exit 2; }
OPTIONS=" ${2:-} ${3:-} "
SETS=$(cd "$(dirname "$0")" && pwd)
RUNTIME=src/beta_engine/experiment_gen2/runtime_l5.py
git worktree add --quiet --detach "$1" 836e2281e
cd "$1"

tree() {
    found=$(git rev-parse 'HEAD^{tree}')
    [ "$found" = "$2" ] || { echo "$1: tree $found, expected $2" >&2; exit 1; }
    echo "$1: $found"
}
add() { # name, expected tree, from, to, paths
    name=$1 expected=$2 from=$3 to=$4
    shift 4
    git diff --binary "$from" "$to" -- "$@" | git apply --quiet --index --3way --whitespace=error ||
        { echo "$name: does not apply" >&2; exit 1; }
    git commit --quiet --no-verify -m "Compose: $name"
    tree "$name" "$expected"
}

git cherry-pick -x abb5c89c5 336f63250 44f82e57f >/dev/null
git cherry-pick -x -X theirs 4b6e13b24 >/dev/null
sed -i '/import window_readers$/d' $RUNTIME # belongs to an experiment that I1 leaves out
git commit --quiet --no-verify --amend --no-edit $RUNTIME
git cherry-pick -x d35b498a7 7b93ccebb >/dev/null
tree "CP-032 and CP-033" 290b3659693f02122920b41d9c427f5870931939
add "CP-034 cold start" 3fa014afa5ae5bd078d0141b85c0d3ff54816f53 de2b508b8 e5d86bfcd src tests
add "CP-035 Replay" dc0c4ae8dc6a030c5ceabbbbf17c034569284bed 8ba0e1d09^ d83c72ea5 \
    src/beta_engine/application/calendar_tour_evidence.py \
    src/beta_engine/domain/tournaments/calendar_tour.py \
    src/beta_engine/domain/tournaments/inspection_inputs.py \
    src/beta_engine/experiment_gen2/content_guard.py \
    src/beta_engine/experiment_gen2/internal.py \
    src/beta_engine/experiment_gen2/l5audit.py \
    src/beta_engine/experiment_gen2/runtime_l5.py \
    tests/experiment_gen2/test_gen2_content_guard.py \
    tests/experiment_gen2/test_gen2_terminal_awards.py \
    tests/experiment_gen2/test_gen2_terminal_digest_reuse.py \
    tests/experiment_gen2/test_replay_segments.py
add "CP-036 memory of Replay" 5eb60ed4a41b2d37167bb07f5b418762dc29a4f6 e3c7832e6 62fbe2b33 src tests
add "CP-036 last fix of the Replay pin" d56ff97134dc8a8b3f1c65512918c517be6a4a23 62fbe2b33 f7d58cd1a src tests
add "CP-038 live play" 9773198f89adf956be9c6aa4d786ab9da66aea27 8fceaf18e 016d11d24 src tests
add "CP-037 past Finals" 1a3ce756feb9555b4a9036d73a61113b41109487 061572752^ 061572752 src tests
add "CP-039 complete reading of a match" b7e00559362f93346abbd4c2e696c856af9a6dca 4988fc14b cd798cdec src tests
add "CP-040 Fork and Restore" f9608f6bc615d4ee0fa626c493efa63cbf759862 cd798cdec f03f2c9d2 src tests
add "CP-043 player history" 641e7f2984deea95ea1581893422d44d41976d29 f03f2c9d2 3dfb5c03f src tests
add "CP-044 closed tournaments" 0c4f27d14b470844cdb1cdab023cc7a904bd5884 3dfb5c03f d3a7d9d82 src tests
add "CP-045 little memory" 4599f4dfdc39cc54197540cf425f7830c7279eae d3a7d9d82 4089d61a3 src tests
add "CP-046 match helpers" d8c29b610d3e5d7736a319051c820c438f45096a 4089d61a3 7d69e2f42 src tests
git apply --index --whitespace=error "$SETS/patches/test_s_recovery_child_budget.diff"
git commit --quiet --no-verify -m "Compose: test of stream S with the child budget of CP-045"
tree "test_s_recovery" cc947333733128a462915f24724d301e78b21e25
add "CP-050 a long session" ed63b0f66935960570bbb5a50f0a8550b613aa4a 7d69e2f42 489eb44be src tests
add "CP-052 helpers between Preview and Execute" f93d86958820fbc51dcfc33db729a702ad26a108 d8aada13a edb7b01c2 src tests
add "CP-052 after its review" 8cb9dee03b6150b294063f563653f24458c8cb99 4fa9ab611^ 4fa9ab611 src tests
add "CP-057 Save" 075597d386dfeaca76f9215f19eac9d3cd307e51 6c7334f72^ 64d1a4282 src tests
add "CP-058 a test that could hang" 131a13aef7bbbc3cb6602d572ef31d3af8d59c74 b46641429^ b46641429 tests
# CP-058 on a tree without held weeks. The branch itself has the form with them, which comes with the option.
git apply --index --whitespace=error "$SETS/patches/window_read.diff"
git commit --quiet --no-verify -m "Compose: CP-058 one tournament of the window"
tree "CP-058 one tournament" e44cf8cecb1cca3f29805b9529b631857b11ae0b
option() { # name, patch
    git apply --index --whitespace=nowarn -C1 "$SETS/patches/$2"
    git commit --quiet --no-verify -m "Compose: option $1 (off)"
}
case "$OPTIONS" in *" held "*) option "CP-051, held weeks" held_weeks_option.diff;; esac
case "$OPTIONS" in *" ahead "*) option "CP-052 to CP-056, next Preview" preview_ahead_option.diff;; esac
case "$OPTIONS" in
    *held*ahead*) tree "both options" 4f062be0bc044104468dc163fefc79df19e4c33c ;;
    *held*) tree "option held" 3ed9c5afe4c9774b7f814f10719c7973e8a1e89c ;;
    *ahead*) tree "option ahead" 5610d4324b39bebf469373e09d19943cacaab145 ;;
esac
