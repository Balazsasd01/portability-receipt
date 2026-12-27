# Upstream validation for 0.4.0

These are selected upstream test modules, run against a release commit and its parent. The fixed suite comes from the release commit. Each side runs twice. This checks runner compatibility and repeatability. It does not establish full project compatibility, downstream adoption, or detection accuracy.

The Windows run used Python 3.14.6. Ten of twelve selected projects produced stable passing comparisons. Blinker failed collection because its pytest configuration requires an asyncio plugin. Humanize failed import because its archived source lacks a generated humanize._version module. Those results remain inconclusive.

The results directory contains the parsed outcomes, exact commits and measured elapsed time. Times include Git snapshot extraction and repeated test processes. They are local observations, unsuitable for ranking project performance.

Run these commands in a fresh virtual environment after reviewing projects.json. Upstream tests execute with your account permissions and may access files and the network.

```sh
python -m pip install . -r benchmarks/requirements.txt
python benchmarks/run.py ../upstream-validation
```

The script exits nonzero if any comparison is inconclusive, regresses or requires review. It does not change upstream tests. The selected tests avoid unrelated build toolchains. Failed setup attempts with different pytest plugin versions were investigated before the recorded run. No failures were changed to passes.

## Recorded comparisons

| Project | Test IDs | Result | Seconds |
|---|---:|---|---:|
| pallets-eco/blinker | 0 | inconclusive | 1.372 |
| kjd/idna | 10 | passed | 2.248 |
| pallets/click | 42 | passed | 3.935 |
| tartley/colorama | 3 | passed | 2.304 |
| hukkin/tomli | 6 | passed | 13.274 |
| pypa/packaging | 18060 | passed | 61.72 |
| pallets/markupsafe | 24 | passed | 2.43 |
| more-itertools/more-itertools | 136 | passed | 35.118 |
| python-humanize/humanize | 0 | inconclusive | 2.197 |
| python-attrs/attrs | 33 | passed | 5.349 |
| pallets/itsdangerous | 297 | passed | 5.458 |
| un33k/python-slugify | 2 | passed | 1.307 |

See the [follow-up investigation](diagnostics/README.md) for a controlled Blinker rerun and the Humanize import diagnosis.
