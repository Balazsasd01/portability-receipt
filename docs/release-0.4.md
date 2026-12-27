# Changes in 0.4.0

- Show readable test names and status labels in Revision Lens. Expand a name to inspect its original test ID. JSON exports retain the original identifiers and statuses.
- Review AST signals for removed tests, fewer assertions, new skips, equality changed to truthiness or presence, and broadened exception expectations. These signals need human review.
- Use the repository root as a composite GitHub Action.
- Browse saved reports at https://balazsasd01.github.io/portability-receipt/.
- Reproduce selected test-module comparisons on twelve pinned upstream repositories. Ten gave stable comparisons. Two remained inconclusive. See benchmarks/README.md for scope, dependencies and raw JSON.
- Package a 256-pixel Marketplace icon.

Local validation ran 39 tests on Windows, with 38 passes and one POSIX-only skip. The hosted matrix passed on Linux, Windows and macOS with Python 3.10 and 3.12. Browser, Action integration and Pages deployment passed. The VS Code extension host repeated the 297-test ItsDangerous comparison.
