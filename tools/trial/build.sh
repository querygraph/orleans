#!/bin/bash
# tools/trial/build.sh DIR: builds each line of tools/trial/builds.txt (NAME COMMIT) as DIR/NAME.
set -euo pipefail
mkdir -p "$1"
root=$PWD
while read -r name commit; do
    at=$RUNNER_TEMP/at-$name
    git worktree add -q --detach "$at" "$commit"
    # One toolchain for all.
    [ -d "$root/.toolchain" ] && ln -s "$root/.toolchain" "$at/.toolchain"
    (cd "$at" && sh tools/arena-build.sh "$1/$name" | grep -v ^note) || exit 1
    [ -d "$root/.toolchain" ] || mv "$at/.toolchain" "$root/.toolchain"
done < tools/trial/builds.txt
sha256sum "$1"/*
