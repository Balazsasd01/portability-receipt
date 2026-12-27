# Six upstream fixes

Each comparison runs the newer commit's original tests twice against its parent and twice against the fix. On Windows with Python 3.14.6 and Portability Receipt 0.6.0, 392 selected tests passed on both commits. Eight failed on the parent and passed on the fix. None skipped. These are selected tests, not complete upstream suites. Project links open the upstream changes and counts open the reports.

| Project | Bug | Tests | Fixed |
|---|---|---:|---:|
| [jinja](https://github.com/pallets/jinja/commit/2eb4542cbab101910d220229a8f09c94f76c19d1) | Overflow converting 1e10000 | 132 | [1](https://balazsasd01.github.io/portability-receipt/jinja.html) |
| [werkzeug](https://github.com/pallets/werkzeug/commit/051fd66352cf8b3f0797249858068dedaead6d39) | Trailing space after Bearer | 124 | [1](https://balazsasd01.github.io/portability-receipt/werkzeug.html) |
| [flask](https://github.com/pallets/flask/commit/7203feabf723edae0286ae5dc64fec8ac4c91735) | IPv6 address and port parsing | 8 | [1](https://balazsasd01.github.io/portability-receipt/flask.html) |
| [python-dotenv](https://github.com/theskumar/python-dotenv/commit/bad5771ce54fd643538f177aab1465e4375e2039) | Parser recovery across CRLF lines | 58 | [2](https://balazsasd01.github.io/portability-receipt/python-dotenv.html) |
| [rich](https://github.com/Textualize/rich/commit/7ef2d05ca8aa3cb405dab2fdf3282e69cf8089e3) | Inline code in a Markdown table | 8 | [1](https://balazsasd01.github.io/portability-receipt/rich.html) |
| [markdown-it-py](https://github.com/executablebooks/markdown-it-py/commit/92826b97b170b70fb8002d4b6e726bc8afe65cd3) | Rule restoration after exceptions | 70 | [2](https://balazsasd01.github.io/portability-receipt/markdown-it-py.html) |

## Reproduce

Use a fresh Python 3.14 virtual environment from the repository root. Read [the pinned commits and test IDs](projects.json) first. This downloads Git objects and executes trusted upstream tests with your account permissions.

```sh
python -m pip install . -r benchmarks/fixes/requirements.txt
python benchmarks/run.py --fixes ../comparisons
```

The runner checks the expected number of tests, the exact IDs that switched from failure to pass, and the newer revision's results. Individual JSON files and a summary are written outside the checkout. See the [saved reports](reports/) or run the [GitHub workflow](../../.github/workflows/fixes.yml).

Flask uses the pytest expression `test_run_from_config`. The python-dotenv comparison excludes the top-level docs directory containing symlinks. The tests and parser are unchanged. Rich expects Pygments 2.19.2 from its poetry.lock. With 2.21.1 the color of print differed and the test failed on both commits. Werkzeug needs ephemeral-port-reserve during collection and markdown-it-py uses pytest-regressions for its data fixture.
