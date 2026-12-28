# Portability Receipt 0.9.0

## Reopen saved results

Run `receipt-tools render saved.json --output review.html` to turn a recorded test comparison, dependency matrix or environment check into a standalone HTML file. Without `--output`, the file is written next to the JSON with an .html extension. Existing files are never replaced. Rendering reads one report and does not run the original tests. Review the data before sharing it. The HTML embeds the report, including any patch.

The [report directory](https://balazsasd01.github.io/portability-receipt/) and all three views share the same dark and light themes. Search the directory by project, fix or commit. Hosted reports link back to the directory and remember the theme for the tab.

## Choose pytest plugins per comparison

In a shared virtual environment, a plugin installed for one project can stop another project from collecting tests. Add `--pytest-no-autoload` to receipt-guard with `--pytest tests` to disable discovery of installed plugins. Add `--pytest-plugin pytest_asyncio.plugin` for a project that needs it. Repeat the flag for additional trusted modules. Built-in plugins, conftest files and project configuration still apply. Use trusted code only.

When pytest returns exit code 1 with results but no failing cases, the guard reports `session_failed` and an inconclusive comparison. The [Arrow example](https://balazsasd01.github.io/portability-receipt/arrow.html) illustrates why a passing subset can still fail a coverage requirement.

## Upstream verification

[Seventeen pinned comparisons](https://github.com/Balazsasd01/portability-receipt/tree/v0.9.0/benchmarks/fixes) cover 718 selected test IDs. Fifty failed on the parent and passed on the fix. The remaining 668 passed on both. No selected tests were skipped. New cases cover Marshmallow, dateutil, distlib, Pyparsing and Filelock. Arrow is a separate diagnostic and excluded from these totals.
