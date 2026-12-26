#!/bin/sh
# Ask Lean's own checker about the cases of tests/oracle (DESIGN.md, sections 2 and 9).
#
#   tools/oracle.sh install     Lean 4.37.0 into the bench container, once
#   tools/oracle.sh record      write tests/oracle/expected.tsv from what Lean says now
#   tools/oracle.sh check       compare Lean with expected.tsv and Orleans with Lean; fails on a difference
#
# The oracle is `leanchecker --from-export` of Lean v4.37.0 (8ace68f13a4e), Linux x86-64, in the
# container orleans-bench. expected.tsv has, for each case: the file's SHA-256, Lean's exit code,
# the stage that failed (parse, replay, kernel or none) and the start of its message.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
version=4.37.0
lean=/work/lean/lean-$version-linux/bin
cases=$root/tests/oracle

install() {
    docker exec "$box" sh -c "
        set -e; mkdir -p /work/lean; cd /work/lean
        [ -x $lean/leanchecker ] && exit 0
        command -v zstd >/dev/null || { apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq zstd >/dev/null; }
        curl -fsSL -o lean.tar.zst https://github.com/leanprover/lean4/releases/download/v$version/lean-$version-linux.tar.zst
        tar --zstd -xf lean.tar.zst; rm lean.tar.zst"
    docker exec "$box" "$lean/lean" --version
}

# Prints one line a case: name, digest, exit code, stage, message, and Orleans's exit code (0 accepts, 1 rejects, 2 can't say).
ask() {
    tar -C "$root/tests" -cf - oracle | docker exec -i "$box" sh -c 'rm -rf /tmp/oracle && tar -xf - -C /tmp'
    docker exec "$box" sh -c "
        cd /tmp/oracle
        echo \"# LEAN_NAT_MAX_SIZE=\${LEAN_NAT_MAX_SIZE:-unset} \$($lean/lean --version)\"
        for f in *.ndjson; do
            $lean/leanchecker --from-export \$f > /tmp/oracle.out 2>&1 && code=0 || code=\$?
            text=\$(tr '\n' ' ' < /tmp/oracle.out | tr -s ' ' | cut -c1-110)
            case \$text in
            *'(kernel)'*) stage=kernel ;;
            *'while replaying'*|*'not found in'*|*Replay*) stage=replay ;;
            *accepts*) stage=none ;;
            *) stage=parse ;;
            esac
            /work/bin/orleans check \$f 1 >/dev/null 2>&1 && ours=0 || ours=\$?
            printf '%s\t%s\t%s\t%s\t%s\t%s\n' \"\${f%.ndjson}\" \"\$(sha256sum \$f | cut -c1-16)\" \$code \$stage \"\$text\" \$ours
        done"
}

case ${1:-check} in
install) install ;;
record)
    ask | cut -f1-5 > "$cases/expected.tsv"
    cat "$cases/expected.tsv"
    ;;
check)
    # Fails if Lean no longer says what expected.tsv says, or if Orleans says anything else
    # than Lean on a case that declines.tsv doesn't list as one it can't decide.
    bad=0
    ask > /tmp/orleans-oracle.$$
    cut -f1-5 /tmp/orleans-oracle.$$ | diff "$cases/expected.tsv" - && echo "Lean says what expected.tsv says." || bad=1
    echo "Orleans: $(docker exec "$box" sh -c 'sha256sum /work/bin/orleans | cut -c1-16')"
    echo "case, Lean's exit code, stage, Orleans's exit code (0 accepts, 1 rejects, 2 can't say):"
    grep -v '^#' /tmp/orleans-oracle.$$ | cut -f1,3,4,6
    grep -v '^#' /tmp/orleans-oracle.$$ | cut -f1,3,6 | while IFS="$(printf '\t')" read -r name lean ours; do
        [ "$lean" = "$ours" ] && continue
        [ "$ours" = 2 ] && grep -qx "$name" "$cases/declines.tsv" && continue
        echo "DIFFERS: $name, Lean $lean, Orleans $ours"
    done > /tmp/orleans-oracle.bad.$$
    cat /tmp/orleans-oracle.bad.$$
    [ -s /tmp/orleans-oracle.bad.$$ ] && bad=1
    rm -f /tmp/orleans-oracle.$$ /tmp/orleans-oracle.bad.$$
    [ $bad = 0 ] || { echo "The oracle check failed."; exit 1; }
    echo "Orleans says what Lean says, but for the declines that are listed."
    ;;
*) sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
