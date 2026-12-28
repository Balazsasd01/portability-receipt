# Revision Lens GitHub Action

Install the runner and your project's test dependencies in the same Python environment. Fetch both revisions. Then use the action. Pin third-party actions to reviewed commit hashes in production.

```yaml
permissions:
  contents: read
steps:
  - uses: actions/checkout@v7
    with:
      fetch-depth: 0
  - uses: actions/setup-python@v7
    with:
      python-version: '3.12'
  - run: python -m pip install "portability-receipt[pytest]==0.10.0"
  # Install your project's test dependencies here.
  - uses: Balazsasd01/portability-receipt@v0.10.0
    with:
      base: HEAD~1
      tests: tests
      runner: pytest
  - uses: actions/upload-artifact@v7
    if: always()
    with:
      name: revision-lens
      path: revision-lens/
```

Results appear in the job summary. The action returns the guard's exit code. Regressions, inconclusive runs and review findings fail the step. The exit-code output remains available. It executes committed test code on the runner. Run fork contributions only in a disposable runner without secrets. Do not use pull_request_target to execute untrusted revisions.

## Static test changes

The AST check flags removed or renamed tests, fewer assertions, added skips, equality changed to truthiness or presence on the same expression, and a specific exception replaced by Exception or BaseException. It compares syntax, not program meaning. Refactoring can trigger review, and many weakened tests remain undetected. Runtime comparisons remain the primary evidence.


## Find a change in CI

The action supports a local repository path (`repo`), a fixed suite revision (`suite-ref`), a filename pattern (`pattern`), pytest selection (`pytest-k`), `fail-on-skip` and `search`. Use the same reviewed version of both the action and CLI. For a checkout of this repository, install `python -m pip install ".[pytest]"` and run the local action with `uses: ./`. See [the full Jinja workflow](../.github/workflows/action.yml).

Set `search` to `regression` to find where a passing test began failing, or `fix` to find where a failing test started passing. The default is `none`. For a fix, explicitly select the revision containing the new test with `suite-ref`. Fetch the full first-parent range and trust all intermediate code.

A step with `id: locate` exposes `steps.locate.outputs.verdict` and `steps.locate.outputs.boundary`. The latter contains the full commit ID only for a resolved search. Use `if: always()` when consuming outputs after nonzero exits. Output artifacts remain under `revision-lens/`. A failed invocation without fresh report files cannot supply a previous run's verdict.

## Source-only test projects

Set `copy-file-links: "true"` when a test imports a symlink to a regular file in the same archive. The copy has its own identity and will not reflect edits to the target. Leave the default in place if a test depends on symlink semantics.

Set `pure-python-flag: WCWIDTH_PYTHON` to run wcwidth's Python implementation without building its C extension. The selected project switch is set to 1 only in the test processes. It must end in `_PYTHON`. The guard does not forward arbitrary values from the host.
