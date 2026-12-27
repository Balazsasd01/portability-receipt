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
  - run: python -m pip install "portability-receipt[pytest]==0.4.0"
  # Install your project's test dependencies here.
  - uses: Balazsasd01/portability-receipt@v0.4.0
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
