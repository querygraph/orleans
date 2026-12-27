#!/bin/bash
# Orleans with K2 at work on every declaration while the file is read, in small pieces (DESIGN.md 18), for the tools that take a
# binary: set ORLEANS_REAL to the real one and give them this.
#
#   ORLEANS_REAL=/work/bin/orleans tools/early-all.sh check FILE THREADS [--lean=...]
size=$(stat -c %s "${2:-/dev/null}" 2> /dev/null || echo 0)
chunk=$((size / 2000))
[ "$chunk" -lt 300 ] && chunk=300
ORLEANS_EARLY=all ORLEANS_CHUNK=$chunk exec "${ORLEANS_REAL:?}" "$@"
