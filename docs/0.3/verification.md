# Verification for 0.3.0

Windows with Python 3.14.6 ran 35 local tests, 34 passed and the POSIX timezone check was skipped. The pytest comparison of pallets/itsdangerous b041087 and 672971d returned 297 passing node IDs with freezegun installed. The VS Code 1.151.1 extension host executed revisionLens.compare on that checkout and checked the same 297 results. Edge exercised the custom listbox, search, theme and export at widths of 390 and 1280 pixels.

The [Linux Docker check](https://github.com/Balazsasd01/portability-receipt/actions/runs/52000054405) captured and replayed MarkupSafe compilation at 4e11127 with python:3.12-slim. The downloaded report recorded a stable control and an overall pass.

## Fixed suite comparisons

At b418744 the source suite ran 34 tests on Windows with 33 passes and one timezone skip. The installed build with HTML and Markdown support repeated the same result. Comparing 5da8ab4 to b418744 with `--unittest tests --pattern test_cli.py --timeout 120` produced 15 passes and one skip on each side. All 16 test IDs agreed across both trials and the native suite.

The [python-slugify reproduction](fixed-tests.md) exercised a failing assertion in a subtest. Edge at 390 and 1280 pixels passed the filter, empty search, theme and JSON round-trip checks on both reports via `python checks/comparison.py comparison.html` with a matching comparison.json alongside it.

## Earlier development builds

Local Windows, Python 3.14.6, Git 2.56.1. Counts include the POSIX timezone skip.

The [first hosted development run](https://github.com/Balazsasd01/portability-receipt/actions/runs/51997031852) passed Linux but failed two working-directory checks on macOS 3.12. The runner now resolves its temporary root before substituting paths. Matrix jobs complete independently.

| Stage | unittest results |
|---|---|
| Imported baseline | 22 passed, 1 skipped |
| Repair output preservation | 23 passed, 1 skipped |
| Guard and first-parent search | 26 passed, 1 skipped |
| Replay | 27 passed, 1 skipped |
| Context, matrix, dashboard and MCP stages | 28 passed, 1 skipped at each stage |
| Installed development build at 231feee | 29 passed, 1 skipped |

Run from the root after installing the extras in the guide.

```sh
python -m unittest discover -s tests
python -m pip check
python -m pip install hypothesis playwright ruff mypy
python checks/properties.py
python checks/mcp_client.py
python examples/demo.py
python checks/dashboard.py demo-report/index.html
ruff check src tests checks
mypy --ignore-missing-imports src
```

The generated JSON profile check and three MCP tool calls passed. Edge was installed locally. Browser checks passed at 390 and 1280 pixels on a fresh two-run demo. Ruff and mypy passed with the flags above. Mypy does not fully check unannotated bodies. The streaming test uses a protocol fixture. No live model or Docker image was tested.

The guide's packaging 24.2 and 25.0 wheels passed installation, pip check and the version-order smoke test in separate environments. The recorded spaces probe replayed successfully at 231feee. Context for guard.py selected 13,638 of 34,904 reachable bytes with a 15,000-byte budget on this checkout.

External smoke check on [MarkupSafe 4e11127](https://github.com/pallets/markupsafe/commit/4e111271b1494995708a9e878a10829b5e10c7ba) passed seven Windows profiles and the control using the original 0.2 runner. This checks compilation only.

```sh
portability-receipt --repo ../markupsafe --ref 4e111271b1494995708a9e878a10829b5e10c7ba -- "{python}" -m compileall -q "{repo}/src"
receipt-guard --base a8615e2 --head 9b1bea8 --repeat 3 --metrics -- python -m compileall -q src
```

With a direct interpreter the compileall medians were 120 vs 125 ms elapsed, 109 vs 109 ms sampled CPU and 18,200,576 vs 18,298,880 bytes sampled peak RSS. These are local observations. Using the Windows venv launcher instead yielded zero sampled CPU for both commands.
