#!/bin/sh
# Follow the projects that Orleans ports from or is measured against (GOALS.md, G4 and G5).
#
#   tools/references.sh pull            fast-forward every clean clone on its main branch
#   tools/references.sh status [NAME]   commits since the reviewed revision, on the paths Orleans follows
#   tools/references.sh pin [NAME]      record the current revision as reviewed
#
# references.lock has one line a reference: name, reviewed revision, date of the review, and the
# paths that matter, separated by tabs. The clones are in $ORLEANS_REFERENCES, by default ~/src/lean;
# the toolchain's (rattle, rat, rox, den) are beside Orleans, in ~/src.
set -u
export GIT_TERMINAL_PROMPT=0
root=$(cd "$(dirname "$0")/.." && pwd -P)
lock=$root/references.lock
home=${ORLEANS_REFERENCES:-$HOME/src/lean}

# Where a reference's clone is.
place() {
    if [ -d "$home/$1/.git" ]; then echo "$home/$1"; else echo "$(dirname "$root")/$1"; fi
}

# The branch that a clone follows: the one its remote calls HEAD.
trunk() {
    git -C "$1" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||'
}

pull_one() (
    name=$1
    cd "$(place "$name")" 2>/dev/null || { echo "$name: no clone"; exit 0; }
    main=$(trunk .)
    branch=$(git symbolic-ref --quiet --short HEAD) || branch=detached
    if [ "$branch" != "$main" ] || [ -n "$(git status --porcelain)" ]; then
        echo "$name: skipped (needs a clean $main branch)"
        exit 0
    fi
    for state in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-apply rebase-merge sequencer BISECT_LOG; do
        if [ -e "$(git rev-parse --git-path "$state")" ]; then
            echo "$name: skipped ($state present)"
            exit 0
        fi
    done
    before=$(git rev-parse --short HEAD)
    git -c http.lowSpeedLimit=1 -c http.lowSpeedTime=60 pull --quiet --tags \
        --no-rebase --ff-only --no-autostash --no-recurse-submodules origin "$main" || exit 1
    echo "$name: $before -> $(git rev-parse --short HEAD)"
)

status_one() {
    name=$1 reviewed=$2 date=$3 paths=$4
    dir=$(place "$name")
    if [ ! -d "$dir/.git" ]; then
        echo "$name: no clone in $home (reviewed $reviewed on $date)"
        return
    fi
    head=$(git -C "$dir" rev-parse --short=12 HEAD)
    # $paths is a list of words on purpose.
    count=$(git -C "$dir" rev-list --count "$reviewed..HEAD" -- $paths 2>/dev/null) || count="?"
    echo "$name: reviewed $reviewed on $date, now $head, $count commits to review on: $paths"
    [ "$count" = 0 ] || [ "$count" = "?" ] || git -C "$dir" log --oneline --no-decorate "$reviewed..HEAD" -- $paths | sed 's/^/    /' | head -"${LINES_SHOWN:-40}"
    newer=$(git -C "$dir" tag --contains "$reviewed" 2>/dev/null | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1)
    [ -z "$newer" ] || echo "    newest release with it: $newer"
}

command=${1:-status}
only=${2:-}
case $command in
pull)
    result=0
    while IFS='	' read -r name reviewed date paths; do
        case $name in ''|'#'*) continue ;; esac
        [ -z "$only" ] || [ "$only" = "$name" ] || continue
        pull_one "$name" || { echo "$name: update failed" >&2; result=1; }
    done < "$lock"
    exit $result
    ;;
status)
    while IFS='	' read -r name reviewed date paths; do
        case $name in ''|'#'*) continue ;; esac
        [ -z "$only" ] || [ "$only" = "$name" ] || continue
        status_one "$name" "$reviewed" "$date" "$paths"
    done < "$lock"
    ;;
pin)
    new=$(mktemp)
    while IFS='	' read -r name reviewed date paths; do
        case $name in
        ''|'#'*) printf '%s\n' "$name${reviewed:+	$reviewed}${date:+	$date}${paths:+	$paths}" ;;
        *)
            if { [ -z "$only" ] || [ "$only" = "$name" ]; } && [ -d "$(place "$name")/.git" ]; then
                reviewed=$(git -C "$(place "$name")" rev-parse --short=12 HEAD)
                date=$(date +%Y-%m-%d)
            fi
            printf '%s\t%s\t%s\t%s\n' "$name" "$reviewed" "$date" "$paths"
            ;;
        esac
    done < "$lock" > "$new"
    mv "$new" "$lock"
    ;;
*)
    sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
    ;;
esac
