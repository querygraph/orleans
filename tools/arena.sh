#!/bin/sh
# The Lean Kernel Arena's tests against Orleans, in the bench container.
#
#   tools/arena.sh sync     copy the Arena's checkout and these scripts into the container
#   tools/arena.sh build    build every test's export with Lean 4.38.0-rc2, and expected.tsv
#   tools/arena.sh libs     build the exports of Init.Prelude, Init and Std, the Arena's library tests
#   tools/arena.sh lean     Lean's own verdict on each -> lean438.tsv
#   tools/arena.sh check    build Orleans, run it on each, and compare
#
# The Arena is ~/src/lean/lean-kernel-arena; its tests are built as its `lka.py` builds them
# (tools/arena/build.py). Lean is /work/lean/lean-4.38.0-rc2-linux in the container: the Arena
# pins v4.38.0-rc1, whose kernel is the same.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
arena=${ORLEANS_ARENA:-$HOME/src/lean/lean-kernel-arena}

case ${1:-} in
sync)
    tar -C "$(dirname "$arena")" --exclude .git --exclude .lake -cf - "$(basename "$arena")" |
        docker exec -i "$box" sh -c 'rm -rf /work/arena/src && mkdir -p /work/arena/src /work/arena/tools /work/arena/bin && tar -xf - -C /work/arena/src --strip-components 1'
    docker cp "$root/tools/arena/build.py" "$box:/work/arena/tools/build.py"
    docker cp "$root/tools/arena/verdicts.sh" "$box:/work/arena/tools/verdicts.sh"
    docker cp "$root/tools/arena/orleans.sh" "$box:/work/arena/tools/orleans.sh"
    docker cp "$root/tools/arena/elan" "$box:/work/arena/bin/elan"
    docker exec "$box" sh -c 'chmod +x /work/arena/bin/elan; python3 -c "import yaml" 2>/dev/null || { apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-yaml >/dev/null; }'
    ;;
build)
    docker exec "$box" bash -c 'cd /work/arena && python3 tools/build.py -j 4'
    ;;
libs)
    # The Arena's `init-prelude`, `init` and `std`: exports of Lean's own libraries.
    docker cp "$root/tools/arena/build.py" "$box:/work/arena/tools/build.py"
    docker exec "$box" bash -c 'cd /work/arena && python3 tools/build.py -j 3 lib:init-prelude lib:init lib:std; ls -la tests/*.ndjson'
    ;;
lean)
    docker exec "$box" bash /work/arena/tools/verdicts.sh
    ;;
check)
    (cd "$root" && "${RAT:-$HOME/src/rat/target/release/rat}" build --release)
    docker cp "$root/cli/.rat/orleans" "$box:/work/bin/orleans"
    docker cp "$root/tools/arena/orleans.sh" "$box:/work/arena/tools/orleans.sh"
    docker exec "$box" bash /work/arena/tools/orleans.sh
    ;;
*)
    sed -n '2,8p' "$0"; exit 2
    ;;
esac
