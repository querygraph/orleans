#!/bin/sh
# Writes cli/src/cases/older from Older.lean, and asks Lean 4.37.0 about each file. Runs wherever that Lean does.
#
#   LEAN4EXPORT=… sh tests/oracle/older/make.sh
#
# LEAN4EXPORT is lean4export of cd26dd8 or later, built with Lean 4.37.0.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
out=$here/../../../cli/src/cases/older
lean=${LEAN437:-$HOME/.elan/toolchains/leanprover--lean4---v4.37.0}
work=$(mktemp -d)
trap 'rm -f "$work/Older.olean" "$work/lists.ndjson" "$work/quotient.ndjson"; rmdir "$work"' EXIT
# From one folder always: Lean makes private names of the path.
(cd "$here" && "$lean/bin/lean" -o "$work/Older.olean" Older.lean)
export LEAN_PATH="$work" LEAN_SYSROOT="$lean"
write() {
    file=$1
    shift
    "$LEAN4EXPORT" Older -- "$@" > "$out/$file.ndjson"
}
write good_older Older.good_and Older.good_eta Older.good_field_of_and Older.good_field_of_rank Older.good_field Older.good_k \
    Older.good_quotient_of_proposition Older.good_quotient Older.good_reach Older.good_recursive_field Older.good_unit Older.partial_k
write units Older.units Older.unit_functions
for name in field field_of_some quotient quotient_of_proposition reach recursive_eta; do
    write "bad_$name" "Older.bad_$name"
done
# Those with small constants of their own for what texts are made of, two of them with the quotient too.
"$LEAN4EXPORT" Older -- Older.lists > "$work/lists.ndjson"
"$LEAN4EXPORT" Older -- Older.lists Quot.lift > "$work/quotient.ndjson"
python3 -I "$here/small.py" "$work/lists.ndjson" "$work/quotient.ndjson" "$out"
# Two files that lie about a type: a recursive one that says it isn't, and a proposition whose recursor
# says that it eliminates into every universe.
python3 -I "$here/lies.py" "$out"
for file in "$out"/*.ndjson; do
    # With its reason: a file can be refused for a mistake of ours that it isn't about.
    said=$("$lean/bin/leanchecker" --from-export "$file" 2>&1) && says=accepts || says="refuses ($(echo "$said" | grep -a -m 1 '(kernel)' | cut -c1-120))"
    echo "$(basename "$file"): Lean 4.37 $says"
done
