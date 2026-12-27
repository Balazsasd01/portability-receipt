# Portability Receipt 0.6.0

## Verify a proposed fix

With a fixed pytest or unittest suite, `--require-fix` requests review (exit 4) if an otherwise passing comparison has no failing test that turns green. Use `--suite-ref HEAD` to check a test added with the fix. A regression still exits 2 and inconclusive results exit 3. Review the changed tests to confirm they cover the intended bug.

```sh
python -m pip install "portability-receipt[pytest]==0.6.0"
receipt-guard --base HEAD~1 --head HEAD --suite-ref HEAD --pytest tests --require-fix --fail-on-skip --html comparison.html
```

Use trusted repositories. The runner executes tests on your machine. Add `--pytest-k "parser and not slow"` to apply the same pytest selection to both commits and the native suite. Static test checks still cover the entire matching module. For a repository with unrelated documentation symlinks, `--exclude-dir docs` omits that top-level directory from all snapshots. The directory must exist at each revision and cannot contain the test suite or be combined with version builds.

## Check for skipped tests

Use `--fail-on-skip` to request review on unexpected skips. The offline report filters skipped IDs. The optional gettext extra adds `--compile-messages` for translation catalogs. [Humanize reproduction](https://github.com/Balazsasd01/portability-receipt/tree/v0.6.0/benchmarks/diagnostics) covers all 631 tests.

## Validation

[Six pinned fixes](https://github.com/Balazsasd01/portability-receipt/tree/v0.6.0/benchmarks/fixes) cover 400 selected tests across Jinja, Werkzeug, Flask, python-dotenv, Rich and markdown-it-py. Eight failed on the parent and all 400 passed on the fixed commits.
