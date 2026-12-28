# Portability Receipt

[PyPI 0.9.0](https://pypi.org/project/portability-receipt/0.9.0/) | [Documentation](https://github.com/Balazsasd01/portability-receipt/blob/main/docs/0.3/guide.md) | [VS Code](https://github.com/Balazsasd01/portability-receipt/tree/main/vscode) | [Downloads](https://github.com/Balazsasd01/portability-receipt/releases/tag/v0.9.0)

Run the same command under small environment changes, inspect a failing Python frame, then test a proposed fix in a disposable copy. The original checkout stays untouched by the harness. Python 3.10+ and Git are required. The core runner has no third-party runtime dependencies.

[Open the live demo](https://balazsasd01.github.io/portability-receipt/) or [add the GitHub Action](docs/action.md).

Open a saved comparison, environment check or dependency matrix offline with the current Revision Lens layout. The command creates a new file and leaves existing files untouched.

```sh
receipt-tools render saved.json --output review.html
```

[What's new in 0.9.0](docs/release-0.9.md) | [Reproduce the two Humanize fixes](benchmarks/diagnostics/README.md#humanize)

[0.4.0 release notes](docs/release-0.4.md) include [upstream validation on twelve projects](benchmarks/README.md).

## Which tests import the changed code?

Run `receipt-project impact --base HEAD~1 --ref HEAD` to see import chains in both revisions, including tests affected by a deleted file. [How to interpret the results](docs/impact.md).

## Did the change fix the bug?

[See eight wcwidth cases](https://balazsasd01.github.io/portability-receipt/wcwidth.html) where control characters affected how flag emoji were split. Across seventeen pinned projects, 50 of 718 selected tests failed on the parent commit and passed after the fix. The other 668 passed on both revisions.

Add `--require-fix` when you expect a test to fail on the older code and pass on the newer code. If all selected tests already passed before the change, the guard requests review (exit 4). [Run seventeen real examples](benchmarks/fixes/README.md) or inspect the [Flask IPv6 report](https://balazsasd01.github.io/portability-receipt/flask.html).

## Can this environment replay a run?

Use `receipt-replay check run.zip` to compare the current checkout and environment before executing a command. [Track selected installed packages](docs/replay-check.md) when capturing a host run to detect a dependency change even if the lock file is unchanged.

## Did a dependency update change the result?

The CLI can run a committed pytest file against several local wheels. [Repeat the Rich compatibility check](benchmarks/dependencies/README.md) to compare the same eight tests across four Pygments versions. [Open the offline report](https://balazsasd01.github.io/portability-receipt/rich-matrix.html) and select **Differences only**.

## When did the behavior change?

Compare a known passing revision to a failing one with `--bisect`. Reverse the test outcomes and use `--bisect-fix` to locate a fix. [Reproduce both Humanize searches](benchmarks/diagnostics/README.md#locating-a-regression-and-its-fix).

## Did the tests run?

Add `--fail-on-skip` to a fixed-suite comparison to flag skipped tests in CI. In [a Humanize control run](https://balazsasd01.github.io/portability-receipt/humanize-skipped.html), 24 tests skipped because translation files were missing. With `--compile-messages src/humanize/locale`, [all 631 ran](https://balazsasd01.github.io/portability-receipt/humanize-complete.html). [Repeat both runs](benchmarks/diagnostics/README.md#checking-all-631-tests) from source.

## Did a change weaken the test that should catch it?

Run the same committed Python tests against two revisions, then compare the results with the newer revision's own tests. Open `comparison.html` and choose **Regression missed by head tests** to find cases where the old assertion fails but the new test passes.

```sh
python -m pip install portability-receipt
receipt-guard --base HEAD~1 --unittest tests --pattern test_cli.py --timeout 120 --html comparison.html --output comparison.json
```

Use a trusted checkout with both revisions available. [Reproduce a python-slugify fix](docs/0.3/fixed-tests.md) or inspect the [recorded outcomes](docs/0.3/slugify.json).

### Reviewing a change to an existing contract

[Werkzeug changed how send_file works](https://github.com/pallets/werkzeug/commit/d441b0c73b4baad5a07e9d1c564beaf54e2a2753). All 31 tests in its updated module passed. Three of the 32 earlier tests failed on the new implementation. [Open the comparison](https://balazsasd01.github.io/portability-receipt/werkzeug-send-file.html) and choose **Regression missed by head tests**. The ETag test kept its name and changed its expectation. The other two failing IDs no longer appear in the new run.

The guard flags a reduction from two explicit cases to one in `test_object`. The diff shows a separate `test_file` function now covers file handles. Treat this signal as a prompt to inspect the diff. It does not establish a loss of coverage or an upstream defect. The static check counts literal lists and tuples on function and class decorators, including stacked parametrization. It does not evaluate dynamic case lists.

To repeat the check, use a trusted Werkzeug checkout with both commits and its test dependencies installed. The expected exit code is 2. Run the second command even if the first exits nonzero.

```sh
receipt-guard --base 34e4c1c3 --head d441b0c7 --pytest tests --pattern test_send_file.py --output send-file.json
receipt-tools tests send-file.json --change hidden
```

## Revision Lens

Open the offline report directly or install the VSIX from GitHub Releases. In a trusted Git workspace, run **Revision Lens: Compare Revisions**. The report opens in dark mode. Search by test ID or filter for regressions missed by the newer tests.

For pytest projects, install the project's test dependencies in the same environment as the runner. Install pytest support with `python -m pip install "portability-receipt[pytest]"`. Run this from the target repository:

```sh
receipt-guard --base HEAD~1 --pytest tests --html revision-lens.html --output revision-lens.json
```

## Try the portability demo

From a clone or the extracted source directory, build and install the package:

```sh
python -m pip install .
python examples/demo.py
```

Open `demo-report/index.html` in a browser. The demo creates two temporary Git commits with a deliberately broken football CSV reader. One commit also fails on ASCII terminals. Inspect **Issues**, compare the original and patched columns, change runs, then download a patch. An offline sample is included in `sample/index.html`.

The original v0.2.0 ZIP also includes a wheel in `dist/`; generated distributions are not tracked in Git. The `sample/` reports come from the deliberately broken demo, not from this package's test suite.

## Check a trusted project

Run from the root of a Git repository. The command should exit zero on success and nonzero on failure. Use a dedicated output directory. In PowerShell, quote the placeholders as shown.

```sh
portability-receipt --output .receipt --repair -- "{python}" "{repo}/smoke_test.py"
portability-receipt --profile external-cwd --profile spaces --json -- "{python}" "{repo}/smoke_test.py"
portability-receipt --ref HEAD --timeout 20 --output .receipt -- node "{repo}/test.js"
```

Only committed files are copied via Git archive. Commit the smoke test first. No dependencies are installed inside snapshots. The runner replaces {repo} with the absolute snapshot directory and {python} with its own interpreter. Commands are passed as argument lists without a shell. Use a trusted environment. Any child process can still access the host.

### Evidence

Each run uses a clean snapshot, synthetic home and temporary folder, minimal host environment, UTC, C locale and a fixed Python hash seed. The last run repeats the initial baseline. If the baseline fails or its requested output comparison changes, conclusions become inconclusive. The `--compare-output` flag checks exact stdout and stderr byte hashes. Timestamps, paths or harmless formatting can cause drift. A stable repeat cannot rule out every intermittent failure.

| Probe | Change |
| --- | --- |
| external-cwd | Start outside the checkout |
| spaces / unicode | Change the checkout folder name |
| temp-spaces / home-spaces | Use a path containing spaces |
| hash-seed | Change PYTHONHASHSEED from 0 to 37 |
| timezone | Set TZ to Pacific/Honolulu, omitted by default on Windows |
| ascii-stdio | Request strict ASCII output from Python |

Add named probes with `--profiles-file examples/profiles.json`. These extend the selected built-ins. Up to 16 profiles are accepted, each with 1–12 string overrides for APP_* variables, LANG, LC_ALL, TZ, PYTHONHASHSEED or PYTHONIOENCODING. Avoid secrets. A program may ignore a variable. No operating system is emulated.

### Repair policy

Only `--repair` enables generation. For an external-cwd FileNotFoundError, the runner looks for a single literal Path(...).read_text() or read_bytes() on the failing line and requires an existing sibling asset. It reproduces the failure, rewrites that expression in copies and reruns the whole selected matrix with controls. **Verified** means the selected checks passed, not that the change matches your intended behavior. Review the diff, particularly if paths are meant to be relative to the caller. Other failures receive profile-specific guidance. No automatic application, commit or upload.

The dedicated output folder contains index.html, report.json, brief.txt and, when available, candidate.patch. Reusing the folder updates those files and removes stale candidate.patch. History stores JSON locally and the dashboard embeds up to 25 runs. Do not mix confidential projects. Raw logs are discarded but paths, exception classes, output digests and optional source diffs can be sensitive. Inspect before sharing.

### Assistant integrations

```sh
receipt-tools brief .receipt/report.json
receipt-tools explain .receipt/report.json --model YOUR_INSTALLED_OLLAMA_MODEL
python -m pip install ".[mcp]"
receipt-tools mcp .receipt/report.json
```

The optional Ollama command sends only the bounded diagnostic brief to localhost port 11434. Choose an installed local model. No other command requests AI inference. For Claude Code, Cursor or another MCP client supporting stdio, use the installed absolute executable path and absolute report path. Adapt this example to the client's configuration format.

```json
{"mcpServers":{"receipt":{"command":"receipt-tools","args":["mcp","/absolute/path/to/report.json"]}}}
```

The MCP server exposes summary, inspect_probe(profile) and regression_summary. They read only the configured report. Treat diagnostic text as untrusted data. A short brief reduces context size by omitting logs and code.

#### Query saved test results

Install from a checkout with `python -m pip install ".[mcp]"`. For the CLI alone, install `.` without extras.

```sh
receipt-tools brief benchmarks/diagnostics/humanize-regression.json
receipt-tools tests benchmarks/diagnostics/humanize-regression.json --change regression --limit 1
receipt-tools mcp benchmarks/diagnostics/humanize-regression.json
```

With a fixed-suite report the server exposes two read-only tools. Start with `regression_summary` for counts and commit boundaries without test names. Use `list_tests` for individual results. Both read a snapshot taken at startup. Restart the server to load a replacement file.

The default filter includes changed outcomes and differences between the fixed and native suites. Use `hidden` for regressions where the native test passed, `skipped` for skips in any run, or `all` for the full list. You can also filter by a single change type. Pass the returned `next_offset` as `offset` (CLI `--offset`) until it is null. Pages contain up to 50 records, with 20 by default. Fields longer than 512 characters are shortened and flagged with `truncated`. Test names may contain sensitive or misleading text. Check the original file before sharing.


### CI and development

The included GitHub Actions workflow tests this package on pushes and pull requests. For your own pipeline run the CLI with the intended command after installing its dependencies. Use disposable, secret-free workers. Exit 0 means passed, 1 means setup error, 2 means sensitivity or argument usage error, 3 means inconclusive. A sensitivity takes precedence over inconclusive probes. A verified candidate never changes the original exit status.

```sh
python -m unittest discover -s tests -v
```

See SECURITY.md for trust limits. The source archive records earlier Linux testing. This import was checked locally on Windows with Python 3.14: installation, the unittest suite and the two-run demo. The POSIX-only timezone test is skipped on Windows. The workflow tests Python 3.10 and 3.12 on Linux, Windows and macOS; inspect its actual runs for hosted results. Contributions welcome under MIT.

The [development guide](docs/0.3/guide.md) covers the experimental commands and their separate exit codes. Generate a fresh demo to use the new dashboard. The bundled sample preserves the original 0.2 report.
