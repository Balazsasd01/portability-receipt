# Diagnosing incomplete pytest comparisons

This follow-up uses the development checkout after 0.4.0. The original [benchmark](../README.md) records the first environment. Test IDs and outcomes are public. Diagnostics use fixed messages so a traceback, exception message or a private missing module name does not become part of the hint.

## Blinker

With Windows, Python 3.12.14 and pytest 8.3.5, pytest treated an unknown asyncio_mode setting as an error. The [control](blinker-control.json) exited 3 without comparable tests. Adding pytest-asyncio 0.23.8 produced [19 passing test IDs](blinker-compat.json) on both commits, with two trials each. These are the same commits and test file as the original validation. This is a separate environment and does not change the original counts.

To repeat in a fresh Python 3.12 environment from this repository, review the upstream code first. The runner executes trusted tests on your machine.

```sh
python -m pip install . pytest==8.3.5
git clone https://github.com/pallets-eco/blinker.git ../blinker
receipt-guard --repo ../blinker --base cfe116fa7912d8dcb0deee4907aa63d1efaadf5b --head 669f3a027828d19786e708b511277fabcd6b9532 --suite-ref 669f3a027828d19786e708b511277fabcd6b9532 --pytest tests --pattern test_signals.py --output control.json --html control.html
```

After the expected nonzero exit, install the plugin and repeat.

```sh
python -m pip install pytest-asyncio==0.23.8
receipt-guard --repo ../blinker --base cfe116fa7912d8dcb0deee4907aa63d1efaadf5b --head 669f3a027828d19786e708b511277fabcd6b9532 --suite-ref 669f3a027828d19786e708b511277fabcd6b9532 --pytest tests --pattern test_signals.py --output compatible.json --html compatible.html
```

## Humanize

The [Humanize report](humanize.json) used the original Windows Python 3.14.6 benchmark environment. The missing import matches the version-file path under the upstream Hatch VCS hook. Without a build the comparison is inconclusive (exit 3). The runner does not execute build hooks automatically.

In the [follow-up](humanize-compat.json), 68 test IDs passed on both commits. Two assertions failed on the parent and passed on [the upstream fix](https://github.com/python-humanize/humanize/commit/2968d44280a68f775db73ddeb2f2fc6c05edac84). The inputs were the float 1.0 and the string "1". Both should format as "1 Byte". The fixed suite came from the newer commit and ran twice per revision. This covers one module, not the entire project.

In a fresh Python 3.14.6 environment, from the Portability Receipt checkout, review both upstream revisions and their build dependencies before running:

```sh
python -m pip install . pytest==9.2.0 hatchling==1.33.0 hatch-vcs==0.5.0 setuptools-scm==10.3.4
git clone --no-checkout https://github.com/python-humanize/humanize.git ../humanize-history
receipt-guard --repo ../humanize-history --base 8059ebe1732c89177709476165f6e87cc76fe1b7 --head 2968d44280a68f775db73ddeb2f2fc6c05edac84 --suite-ref 2968d44280a68f775db73ddeb2f2fc6c05edac84 --pytest tests --pattern test_filesize.py --build-version-file src/humanize/_version.py --output humanize.json --html humanize.html
```

Omit `--build-version-file src/humanize/_version.py` to reproduce the collection error. Use a full clone with upstream tags. The two generated file hashes in the JSON report identify the exact bytes used locally. Build tool versions and line endings can affect them.

The collector classifies the first collection error or a pytest configuration failure. Plugin output and custom project layouts can prevent recognition. Check the upstream project instructions before changing dependencies. The diagnostics field is optional. Historical reports still render without it.

## Checking all 631 tests

Use the main branch and a fresh Python 3.14 environment. From this checkout, with the full Humanize clone described above, run these commands against trusted revisions. The build hooks and tests execute on your machine.

```sh
python -m pip install ".[gettext]" polib==1.2.0 pytest==9.2.0 hatchling==1.33.0 hatch-vcs==0.5.0 setuptools-scm==10.3.4 freezegun==1.5.5
receipt-guard --repo ../humanize-history --base 8059ebe1732c89177709476165f6e87cc76fe1b7 --head 2968d44280a68f775db73ddeb2f2fc6c05edac84 --suite-ref 2968d44280a68f775db73ddeb2f2fc6c05edac84 --pytest tests --build-version-file src/humanize/_version.py --fail-on-skip --timeout 90 --output skipped.json --html skipped.html
```

The control should exit 4 (review). Then run:

```sh
receipt-guard --repo ../humanize-history --base 8059ebe1732c89177709476165f6e87cc76fe1b7 --head 2968d44280a68f775db73ddeb2f2fc6c05edac84 --suite-ref 2968d44280a68f775db73ddeb2f2fc6c05edac84 --pytest tests --build-version-file src/humanize/_version.py --compile-messages src/humanize/locale --fail-on-skip --timeout 90 --output complete.json --html complete.html
python checks/verify_humanize.py skipped.json complete.json
```

The [control](humanize-skipped.json) and [compiled run](humanize-complete.json) used Windows, Python 3.14.6 and the same 631 IDs, with two trials per revision. All 24 previously skipped translation tests passed on both commits. The remaining 607 outcomes stayed the same. The older revision passed 629 tests and failed two. The newer revision passed all 631. The [manual GitHub workflow](../../.github/workflows/humanize.yml) repeats this comparison on Linux.

The optional gettext extra uses polib to compile each language's LC_MESSAGES/*.po files. The runner checks each binary with Python's GNUTranslations reader and copies it into fresh snapshots. It refuses to replace committed MO files. This is a compilation step, not a substitute for GNU msgfmt's format checks.

For either fixed-suite runner, --fail-on-skip raises an otherwise passing comparison to review if a base, head or native result is skipped. Expected failures are separate. A regression still exits 2 and inconclusive results still exit 3. To inspect skips in the offline report, select **Skipped in any run**.

## Locating a regression and its fix

Start from the full clone and environment above. Older Humanize configurations import a coverage warning class even when coverage measurement is off. Install coverage and use the 0.7.0 checkout.

```sh
python -m pip install . coverage==7.18.1
receipt-guard --repo ../humanize-history --suite-ref 2968d44280a68f775db73ddeb2f2fc6c05edac84 --pytest tests --pattern test_filesize.py --pytest-k "test_args58 or test_args59" --build-version-file src/humanize/_version.py --timeout 90 --base 073a00b4cae648cb79e494eefb0389f5b038ffce --head c11c08add7cfe22de4f27cd275c89a789c970dae --bisect --output regression.json --html regression.html
```

The expected exit is 2. Run the second comparison separately:

```sh
receipt-guard --repo ../humanize-history --suite-ref 2968d44280a68f775db73ddeb2f2fc6c05edac84 --pytest tests --pattern test_filesize.py --pytest-k "test_args58 or test_args59" --build-version-file src/humanize/_version.py --timeout 90 --base c11c08add7cfe22de4f27cd275c89a789c970dae --head 2968d44280a68f775db73ddeb2f2fc6c05edac84 --bisect-fix --require-fix --output fix.json --html fix.html
```

Two tests from 4.12.3 check that a float and a string both produce "1 Byte". The [regression report](humanize-regression.json) brackets the failure between fd230cf and [fb61d5a](https://github.com/python-humanize/humanize/commit/fb61d5aae902e4526cd733a90d7a96ecded11b0e), where integer formatting changed. The 4.12.1 native suite used the same parameter indices for different inputs. Their different node IDs appear separately. The [fix report](humanize-fix.json) brackets recovery between 8059ebe and [2968d44](https://github.com/python-humanize/humanize/commit/2968d44280a68f775db73ddeb2f2fc6c05edac84).

Both searches assume one transition along the first-parent chain. Each probe checks the same set of changed tests. Mixed results, missing tests and different exception types are unknown. The search tries nearby revisions, stopping after eight unknown probes or when no testable midpoint remains. A blocked search reports bounds instead of naming a culprit. Setup errors such as a failed wheel build still stop the command. The fix search implies --require-fix and requests review when the transition cannot be isolated. Only run this on trusted history. Each probe can execute builds and tests.

## Arrow

For the complete suite see the [February replay](arrow-full.json), [workflow](../../.github/workflows/arrow.yml) and [clock settings](../../docs/release-0.10.md).

[The saved comparison](arrow.json) records an inconclusive run. At [05cd9b4](https://github.com/arrow-py/arrow/commit/05cd9b47d0db1c22b44cb739832f1b9701855313) both selected tests passed in a direct Windows run, but pytest measured 41.58% coverage against a 99% threshold. The guard reports a failed session without inferring which policy caused it. No test IDs from this run count toward the upstream fix totals.

With the Arrow repository cloned at ../arrow and the [benchmark dependencies](../fixes/requirements.txt) installed, use these commands from this repository. Expect guard exit 3.

```sh
python -m pip install python-dateutil==4.0.0 pytz==2026.6
receipt-guard --repo ../arrow --base ea756ea779468b0c6a9f45439dc05cfd5e71ee1e --head 05cd9b47d0db1c22b44cb739832f1b9701855313 --pytest tests --suite-ref 05cd9b47d0db1c22b44cb739832f1b9701855313 --pattern test_arrow.py --pytest-k "TestArrowHumanize and test_month" --require-fix --fail-on-skip --output arrow.json
```
