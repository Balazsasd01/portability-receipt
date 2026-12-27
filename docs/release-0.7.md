# Portability Receipt 0.7.0

Install the CLI in the Python environment used by your project.

```sh
python -m pip install "portability-receipt[pytest,gettext]==0.7.0"
```

## From a failing test to a commit

The guard can now search for a repair with --bisect-fix. It records intermediate results, tries nearby revisions when a midpoint is inconclusive, and reports bounds if it cannot isolate a change. Both directions assume one transition along first-parent history. Only use trusted commits. Builds and tests execute with your account permissions.

Two tests from Humanize 4.12.3 locate [the formatting regression](https://balazsasd01.github.io/portability-receipt/humanize-regression.html) and [the fix](https://balazsasd01.github.io/portability-receipt/humanize-fix.html). The GitHub Action exposes the located commit as an output. Revision Lens 0.5.0 for VS Code adds a command to view its diff.

## Dependency and replay checks

- [Compare four Pygments releases](https://balazsasd01.github.io/portability-receipt/rich-matrix.html) on the same Rich commit. Matrix runs a pytest file twice per wheel and records installed versions. Only the inline code test changed in this example.
- [Check a replay bundle](https://github.com/Balazsasd01/portability-receipt/blob/v0.7.0/docs/replay-check.md) without executing its test command. Track selected host packages to spot dependency drift.
- Strict pytest configurations now report missing warning filter imports without saving the exception text.

## Find relevant tests

[Static impact analysis](https://github.com/Balazsasd01/portability-receipt/blob/v0.7.0/docs/impact.md) shows import chains before and after a change, including deleted modules. Treat the results as investigation hints. They cannot establish runtime coverage.
