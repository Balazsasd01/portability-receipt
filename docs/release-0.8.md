# Portability Receipt 0.8.0

A failing subtest can be followed by a passing parent or a skipped teardown. The guard now retains that failure. This matters for [Pathspec](https://balazsasd01.github.io/portability-receipt/python-pathspec.html), where one test exercises several patterns. A missing result on the older commit now appears as a specific assertion failure.

## Install

```sh
python -m pip install "portability-receipt[pytest]==0.8.0"
```

Use pytest 9 for native subtest reporting. The core CLI still supports Python 3.10 and later without runtime dependencies.

## Compare source snapshots

For projects with file symlinks, opt in with `--copy-file-links`. Each direct, relative target must be an ordinary file in the same archive. The guard creates independent copies and counts them against the extraction limit. A copy does not track subsequent writes to its source. Use the default strict mode for tests of symlink behavior.

Some projects require an explicit switch to use their Python implementation. In a trusted wcwidth checkout with both commits, pytest and pytest-cov installed, run the following command.

```sh
receipt-guard --base d137ffb846aa --head f22d46528978 --suite-ref f22d46528978 --pytest tests --pattern test_grapheme.py --pytest-k test_wide_unicode_graphemes --pure-python-flag WCWIDTH_PYTHON --copy-file-links --require-fix --fail-on-skip --output flags.json --html flags.html
receipt-tools tests flags.json --change fixed
```

The Python switch is set to 1 in every test run. Both new options are recorded in the comparison and supported by the GitHub Action. Tests execute with your account permissions. Use trusted code only.

## Review saved evidence

- Use `receipt-tools brief` for counts, local diagnostic hints and Git search boundaries. Use `receipt-tools tests` for bounded pages of individual outcomes. With the optional MCP extra, a saved comparison exposes `regression_summary` and `list_tests` over stdio.
- Offline reports render at most 100 rows per page. Search covers all test IDs and JSON export preserves the entire report.
- Test review flags reductions in literal pytest case lists. A refactoring can legitimately move those cases into separate functions.
- Dependency reports show all changed installed versions, including packages added or removed between trials.

## Reproducible checks

[The validation set](https://github.com/Balazsasd01/portability-receipt/tree/v0.8.0/benchmarks/fixes) covers 560 selected tests across twelve projects. Each project's fixed suite ran twice against the parent and twice against the change. 525 tests passed on both revisions and 35 went from failure to pass. The [interactive reports](https://balazsasd01.github.io/portability-receipt/) include the recorded outcomes.
