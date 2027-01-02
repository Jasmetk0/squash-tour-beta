#!/usr/bin/env bash
# Cloud Linux only. Run from pristine I1 on an idle host. Never auto-install.
set -euo pipefail
umask 077
ulimit -c 0
phase=${1:?choose check, proof, timing, profile or synthetic}
U2=$(cd "$(dirname "$0")" && pwd -P)
U=$(dirname "$U2")/phase2_u_lossless_footprint
export PYTHONPATH="$U:$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
unset U_ENCODER U_NATIVE U2_LIBRARY
test "$(uname -s)" = Linux
test "$(git rev-parse HEAD)" = 836e2281ea38ac667b2d9be35febacff4c8d0d9d
git diff --exit-code --quiet HEAD -- src tests
test "$(git -C "$U2" rev-parse HEAD:experiments/phase2_u_lossless_footprint)" = \
     "$(git -C "$U2" rev-parse 5dfa8ff8b2110d96994c2e48b497f939a05f2aa2:experiments/phase2_u_lossless_footprint)"
git -C "$U2" diff --exit-code --quiet HEAD -- . ../phase2_u_lossless_footprint
test -z "$(git -C "$U2" ls-files --others --exclude-standard -- . ../phase2_u_lossless_footprint)"
test "$(df -Pk "${TMPDIR:-/tmp}" | awk 'END {print $4}')" -ge 4194304
OUT=$(mktemp -d "${TMPDIR:-/tmp}/u2.XXXXXXXX")
OUT=$(cd "$OUT" && pwd -P)
export TMPDIR="$OUT"
export PYTHONHASHSEED=0
printf 'Private output %s\n' "$OUT"
git -C "$U2" rev-parse HEAD 'HEAD^{tree}' > "$OUT/revision"
python -B -c 'import sys,sqlite3,zlib,platform;print(sys.version,sqlite3.sqlite_version,zlib.ZLIB_RUNTIME_VERSION,platform.platform())' > "$OUT/environment"
run_case() {
    local name=$1 seconds=$2 code
    shift 2
    printf '%s started\n' "$name" >&2
    if timeout -k 10s "${seconds}s" "$@" > "$OUT/$name.stdout" 2> "$OUT/$name.stderr"; then
        code=0
    else
        code=$?
    fi
    printf '%s\t%s\n' "$name" "$code" >> "$OUT/exits.tsv"
    if (( code != 0 )); then
        printf '%s failed with %s, see %s\n' "$name" "$code" "$OUT" >&2
        return "$code"
    fi
}
case "$phase" in
    check|proof|timing|profile|synthetic) ;;
    *) exit 2 ;;
esac
# ASan reserves large virtual ranges. The standalone driver sets its own limits.
if [[ $phase == check ]]; then
    run_case syntax 30 python -B -c '
from pathlib import Path
import sys
for p in sorted(Path(sys.argv[1]).rglob("*.py")):
    compile(p.read_bytes(), str(p), "exec")
    print(p.name)
' "$U2"
    (ulimit -Sv 2097152; run_case python 240 python -B "$U2/test_codec.py")
    run_case compilers 900 python -B "$U2/decoder/check.py"
fi
if [[ -z ${CXX:-} ]]; then
    CXX=g++
    if ! command -v g++ >/dev/null; then CXX=clang++; fi
fi
"$CXX" --version > "$OUT/compiler"
compiler=$(head -n 1 "$OUT/compiler")
LIB=$OUT/u2.so
# Use a subshell for ordinary unit checks. Preserve the parent limits for
# closed.py, which controls monitoring, the CLI and the I1 oracle separately.
(
    ulimit -Sv 2097152
    ulimit -Sf 524288
    run_case build 120 "$CXX" -std=c++17 -Wall -Wextra -Werror -pedantic -O3 \
        -fPIC -shared -fvisibility=hidden "$U2/encoder/encode.cpp" "$U2/decoder/decode.cpp" \
        -lz -o "$LIB"
    if [[ $phase == check ]]; then
        export U2_LIBRARY="$LIB"
        run_case native 240 python -B "$U2/test_codec.py"
        run_case counters 60 python -B "$U2/encoder/test_profile.py"
        run_case bench-tests 210 python -B "$U2/bench/test_bench.py"
    fi
)
flags=(--library "$LIB" --compiler "$compiler")
if [[ $phase == synthetic ]]; then
    size=${2:?use one of 1, 32, 100, 1024}
    case "$size" in
        1) split=train ;;
        32|100|1024) split=heldout ;;
        *) exit 2 ;;
    esac
    for candidate in wide adaptive; do
        run_case "$split-$size-$candidate" 3630 python -B "$U2/bench/run.py" \
            --mib "$size" --partition "$split" --candidate "$candidate" \
            --seconds 3600 --worker-seconds 600 "${flags[@]}"
    done
    exit 0
fi
: "${D:?directory of private generated I1 fixtures}"
: "${SHA61:?trusted W61 file receipt}"
: "${SHA52:?trusted W52 file receipt}"
for w in 61 52; do
    sha=$SHA61
    if [[ $w == 52 ]]; then sha=$SHA52; fi
    src="$D/w$w.sqlite"
    case "$phase" in
        check)
            run_case "plan-$w" 630 python -B "$U2/transcode.py" plan "$src" "$sha"
            run_case "offline-$w" 930 env U2_FIXTURE="$src" U2_RECEIPT="$sha" U2_LIBRARY="$LIB" \
                python -B "$U2/test_offline.py"
            ;;
        proof)
            run_case "proof-$w" 1830 python -B "$U2/closed.py" proof "$src" "$sha" "$w" "${flags[@]}"
            ;;
        timing)
            run_case "codec-$w" 930 python -B "$U2/bench/run.py" --source "$src" \
                --receipt "$sha" --weeks "$w" "${flags[@]}"
            run_case "paired-$w" 1830 python -B "$U2/closed.py" paired "$src" "$sha" "$w" "${flags[@]}"
            ;;
        profile)
            run_case "profile-$w" 930 python -B "$U2/bench/run.py" --source "$src" \
                --receipt "$sha" --weeks "$w" "${flags[@]}" --profile
            ;;
    esac
done
