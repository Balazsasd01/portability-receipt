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
