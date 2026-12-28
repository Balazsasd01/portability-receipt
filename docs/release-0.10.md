# Portability Receipt 0.10.0

## Replay calendar-dependent pytest failures

Install `python -m pip install "portability-receipt[clock]==0.10.0"`. Add `--pytest-start 2025-02-14T12:00:00Z` to a receipt-guard pytest comparison to start every trial at the same UTC instant. Time advances during the run. This changes supported Python clock calls in the pytest process only. The system clock, external services and separate processes keep their own time. Reports record the requested start.

## Arrow

[The partial run](https://balazsasd01.github.io/portability-receipt/arrow.html) failed the 99% coverage requirement. [The full Windows run](https://balazsasd01.github.io/portability-receipt/arrow-full.html) preserves that threshold. Starting in February exposes two month-length failures in the parent revision. Both pass after the change. Arrow skips its negative timestamp test on Windows. The guard still asks for review because upstream removed test_month_plus_4_days. The [Linux check](https://github.com/Balazsasd01/portability-receipt/blob/v0.10.0/.github/workflows/arrow.yml) requires all 1859 cases (including two localtime cases specific to the Linux runner) to pass on the newer revision and checks the removal explicitly.

## Selected upstream fixes

Click, attrs and more-itertools add 177 test IDs and 12 fixes. The [gallery](https://balazsasd01.github.io/portability-receipt/) now compares 895 selected tests across 20 projects. Arrow is separate.
