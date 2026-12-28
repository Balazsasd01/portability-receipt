# Twenty upstream fixes

Each comparison runs the newer commit's original tests twice against its parent and twice against the fix. On Windows with Python 3.14.6 and Portability Receipt 0.10.0, 833 selected tests passed on both commits. Sixty-two failed on the parent and passed on the fix. None skipped. These are selected tests, not complete upstream suites. Project links open the upstream changes and counts open the reports.

| Project | Bug | Tests | Fixed |
|---|---|---:|---:|
| [jinja](https://github.com/pallets/jinja/commit/2eb4542cbab101910d220229a8f09c94f76c19d1) | Overflow converting 1e10000 | 132 | [1](https://balazsasd01.github.io/portability-receipt/jinja.html) |
| [werkzeug](https://github.com/pallets/werkzeug/commit/051fd66352cf8b3f0797249858068dedaead6d39) | Trailing space after Bearer | 124 | [1](https://balazsasd01.github.io/portability-receipt/werkzeug.html) |
| [flask](https://github.com/pallets/flask/commit/7203feabf723edae0286ae5dc64fec8ac4c91735) | IPv6 address and port parsing | 8 | [1](https://balazsasd01.github.io/portability-receipt/flask.html) |
| [python-dotenv](https://github.com/theskumar/python-dotenv/commit/bad5771ce54fd643538f177aab1465e4375e2039) | Parser recovery across CRLF lines | 58 | [2](https://balazsasd01.github.io/portability-receipt/python-dotenv.html) |
| [rich](https://github.com/Textualize/rich/commit/7ef2d05ca8aa3cb405dab2fdf3282e69cf8089e3) | Inline code in a Markdown table | 8 | [1](https://balazsasd01.github.io/portability-receipt/rich.html) |
| [markdown-it-py](https://github.com/executablebooks/markdown-it-py/commit/92826b97b170b70fb8002d4b6e726bc8afe65cd3) | Rule restoration after exceptions | 70 | [2](https://balazsasd01.github.io/portability-receipt/markdown-it-py.html) |
| [cachetools](https://github.com/tkem/cachetools/commit/ec33a65abac52f1e04a3946274b3ccbfcd819f0b) | TTL ordering when the timer moves backwards | 49 | [1](https://balazsasd01.github.io/portability-receipt/cachetools.html) |
| [python-semver](https://github.com/python-semver/python-semver/commit/011d37aced80bd24b6744717132b0126aa537967) | Undefined version components in slices | 60 | [7](https://balazsasd01.github.io/portability-receipt/python-semver.html) |
| [boltons](https://github.com/mahmoud/boltons/commit/1e6c79503e0926a64618b840d009aab58e176abb) | Month boundaries, time zones and duration parsing | 17 | [4](https://balazsasd01.github.io/portability-receipt/boltons.html) |
| [wcwidth](https://github.com/jquast/wcwidth/commit/f22d4652897824fc2fbabdc11181d233f8445ace) | Flag emoji after control characters | 24 | [8](https://balazsasd01.github.io/portability-receipt/wcwidth.html) |
| [python-pathspec](https://github.com/cpburnz/python-pathspec/commit/44df5ef6cab78130482d100e25c16d1d8e4bddd9) | Nested POSIX character classes | 4 | [1](https://balazsasd01.github.io/portability-receipt/python-pathspec.html) |
| [platformdirs](https://github.com/tox-dev/platformdirs/commit/0b4de5f51b8ca3c8b33264eb650aed0254fd21e5) | Directory suffixes in file lookups | 6 | [6](https://balazsasd01.github.io/portability-receipt/platformdirs.html) |
| [marshmallow](https://github.com/marshmallow-code/marshmallow/commit/5761beab3985d654d712f9326e08bfb2e2ec9c4c) | Empty data keys in Pluck fields | 2 | [2](https://balazsasd01.github.io/portability-receipt/marshmallow.html) |
| [dateutil](https://github.com/dateutil/dateutil/commit/d23ff760f8448b51579016d96f39590018445724) | Day 366 in leap years | 92 | [2](https://balazsasd01.github.io/portability-receipt/dateutil.html) |
| [distlib](https://github.com/pypa/distlib/commit/d95742e11df8bccd89b20b41ccddb11a7a1b45e7) | Matching version prefixes | 12 | [1](https://balazsasd01.github.io/portability-receipt/distlib.html) |
| [pyparsing](https://github.com/pyparsing/pyparsing/commit/cd15b715182d2f8eb31ea1d511c3f755209ef35f) | Numeric escapes in quoted strings | 48 | [6](https://balazsasd01.github.io/portability-receipt/pyparsing.html) |
| [filelock](https://github.com/tox-dev/filelock/commit/5249496f29f849cf764e0c059da709ffb294a98c) | Conflicting intervals on a shared lock | 4 | [4](https://balazsasd01.github.io/portability-receipt/filelock.html) |
| [more-itertools](https://github.com/more-itertools/more-itertools/commit/c629214760c78c0a2235e896d335cccfb3a64466) | Numeric ranges above sys.maxsize | 2 | [2](https://balazsasd01.github.io/portability-receipt/more-itertools.html) |
| [click](https://github.com/pallets/click/commit/c53d3732b98c764932e146c007146ad402acb229) | Empty environment variable names | 163 | [9](https://balazsasd01.github.io/portability-receipt/click.html) |
| [attrs](https://github.com/python-attrs/attrs/commit/c9efbf15a44d364989286658100390849db5aa72) | Missing exports in star imports | 12 | [1](https://balazsasd01.github.io/portability-receipt/attrs.html) |

## Selection and limits

- SemVer imports examples through relative symlinks. Both SemVer and wcwidth use `--copy-file-links`. wcwidth selects `test_wide_unicode_graphemes` in Python mode. Its optional C implementation and external Unicode data files are outside this comparison.
- Pathspec runs `BracketRangeTest` with pytest 9 subtest support. A wider exploratory run reported two other tests with skipped subtests for optional RE2 or Hyperscan backends. Those tests are outside the four selected cases.
- Platformdirs builds its version file from Git tags. The shared selection covers six slash and dot cases. A separate Windows run also reproduced the four Windows-only backslash cases. They are excluded from the cross-platform totals.
- Counts refer to test IDs. A failure in a subtest counts once under its parent ID. Passing these tests confirms the observed behavior for these commits and dependencies only.

Filelock builds its version module from tags. Pyparsing copies internal file links into the snapshot. Marshmallow uses simplejson and the America/Chicago time zone. The manifest disables pytest plugin discovery and lists modules explicitly so that installing pytest-asyncio for Filelock does not affect Jinja.

## Reproduce

Use a fresh Python 3.14 virtual environment from the repository root. Read [the pinned commits and test IDs](projects.json) first. This downloads Git objects and executes trusted upstream tests with your account permissions.

```sh
python -m pip install . -r benchmarks/fixes/requirements.txt
python benchmarks/run.py --fixes ../comparisons
```

The runner checks the expected number of tests, the exact IDs that switched from failure to pass, and the newer revision's results. Individual JSON files and a summary are written outside the checkout. See the [saved reports](reports/) or run the [GitHub workflow](../../.github/workflows/fixes.yml).

Flask uses the pytest expression `test_run_from_config`. The python-dotenv comparison excludes the top-level docs directory containing symlinks. The tests and parser are unchanged. Rich expects Pygments 2.19.2 from its poetry.lock. With 2.21.1 the color of print differed and the test failed on both commits. Werkzeug needs ephemeral-port-reserve during collection and markdown-it-py uses pytest-regressions for its data fixture.
