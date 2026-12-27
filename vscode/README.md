# Revision Lens

Install the VSIX in VS Code via Extensions > Install from VSIX. Install Portability Receipt with the pytest extra in the Python environment that has your project dependencies. Set revisionLens.executable to its absolute receipt-guard executable if it is outside PATH.

Open a trusted Git folder and run **Revision Lens: Compare Revisions** from the command palette. Choose pytest or unittest, a base revision and the test directory. Head is the current commit. The comparison runs historical code with your account permissions. Reports are stored in VS Code workspace storage and open in your browser. Use **Revision Lens: Open Last Report** to revisit the latest comparison.

## Find the commit behind a change

Version 0.5.0 adds two commands. For fix searches install the development CLI from the repository root with `python -m pip install ".[pytest]"`. Portability Receipt 0.6.0 on PyPI only supports the regression direction.

1. Open a trusted Git repository containing the entire range. Install the project's test dependencies in the same environment as receipt-guard.
2. Run **Revision Lens: Find Regression or Fix**. Choose the direction, the last revision, the test file pattern, the runner, the base revision, the test folder and the revision that supplies the tests.
3. Choose **Show diff** when the search succeeds, or run **Revision Lens: Show Located Commit Diff** later. The editor displays the Git diff between the adjacent revisions without changing your checkout. The diff may include private source code.

The search assumes a single change of behavior along the first-parent history. It runs historical code with your account permissions. If a boundary cannot be identified, inspect **Open Last Report** for intermediate results.

To repeat the Jinja example, use a clone of pallets/jinja and select Find fix, head `2eb4542`, pattern `test_filters.py`, pytest, base `3d0a7d7`, directory `tests` and suite `2eb4542`. The test for `1e10000` should start passing at `2eb4542`.
