# Orleans on First Pair

slug: orleans
shelf: formal-verification, programming, querygraph
default_edition: full

## Ownership

Orleans owns the [manuscript](book/chapters/), [experiments](book/lab/), [sources](book/sources/), [artwork](docs/blog/orleans/assets/), [typography](book/layout.typ) and [build manifest](book.build.json). First Pair owns the shared builder, reader and public catalog. See the shared rules at `~/src/firstpair/AGENTS.md`.

The primary shelf is Formal Verification. Programming and QueryGraph list the same edition. The title follows the original cover. The program described in this edition checks Lean 4 exports. The Arena table in the book is a dated observation. Keep its source table and generation time together.

## Build and verify

From the root of the owning checkout, with First Pair checked out beside it and the publishing toolchain installed, run

```sh
python3 -IB book/tools/check.py
"$HOME/src/firstpair/publishing/scripts/build-library-book.sh" --repo-root "$PWD"
"$HOME/src/firstpair/publishing/scripts/verify-library-book.sh" "$PWD/book/dist"
```

The edition number lives in `book/VERSION`. The builder stamps it with the source commit. The chapters in `book/chapters` are the editable source. The single manuscript, HTML, PDF and EPUB are generated locally under `book/build` and `book/dist`.

The [laboratory](book/lab/README.md) includes an offline HTML companion with six experiments. The build generates it as `book/build/orleans-lab.html`. It can also be built separately with `python3 -IB book/tools/reader.py`. The companion is separate from the four First Pair formats.

## Publish

### Check the catalog entry locally

This is a single full edition. The source branch is `astra/orleans-book`. Start from that branch and check the generated editions before resolving the plan. The extra HTML file supplies [the six exercises](https://firstpair.org/learn/orleans/).

```sh
owning_repo="$PWD"
(
  cd "$HOME/src/firstpair"
  npm run library:publish -- "$owning_repo" \
    --title "Orleans" --kicker "Lean 4 implemented in Rattle" \
    --accent "#075968" \
    --description "How a new Lean checker went from 60.7 to 8.35 seconds on Mathlib, and what three identical executables with different proofs taught us about Rat, the Den and continuous proving across languages." \
    --source "https://github.com/querygraph/orleans/tree/astra/orleans-book" \
    --tutorial "$owning_repo/book/build/orleans-lab.html" \
    --tags "Lean,Rattle,Mathlib,Rat,Continuous proving,Formal verification" \
    --lang en --dry-run --no-build --no-smoke --no-deploy --no-icloud
)
```

### Release the edition

For an authorized public release, check that both the source branch and First Pair are clean and pushed. Inspect the plan for the full edition, the interactive tutorial and all three shelves. Run the command above a second time, removing `--dry-run --no-build --no-smoke --no-deploy --no-icloud`. This publishes the complete edition and copies the versioned PDF and EPUB to the First Pair delivery folder. The publisher commits and pushes the catalog and generated route maps.

Verify the [book page](https://firstpair.org/books/orleans/), [web edition](https://firstpair.org/read/orleans/), [chapter index](https://firstpair.org/read/orleans/chapters/), [PDF](https://firstpair.org/orleans/pdf/), [EPUB](https://firstpair.org/orleans/epub/) and [laboratory](https://firstpair.org/learn/orleans/). Check the source stamp against the two downloads.
