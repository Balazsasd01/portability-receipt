# Reproduce a change with one fixed unittest suite

[python-slugify change #204](https://github.com/un33k/python-slugify/commit/c9e9698c70c8fe1ffe6e13158bb19a6251471b8b) changed how truncation handles repeated delimiters and added tests in the same commit. To check the fix, take the new test file back to the parent revision. Run from a clone of Portability Receipt in a clean virtual environment after reviewing the upstream code. These commands execute tests with your account's permissions.

```sh
python -m pip install . text-unidecode==1.3
git clone https://github.com/un33k/python-slugify.git ../slugify-check
receipt-guard --repo ../slugify-check --base b91081447b68517081089aeb758628036fd79222 --head c9e9698c70c8fe1ffe6e13158bb19a6251471b8b --suite-ref c9e9698c70c8fe1ffe6e13158bb19a6251471b8b --unittest tests --pattern test_modern_word_boundary.py --output slugify.json --html slugify.html --summary slugify.md
```

Open slugify.html. On Windows with Python 3.14.6 both trials gave the following [results](slugify.json).

| Test | Parent code | Updated code |
|---|---|---|
| Replacement delimiters are budgeted and preserved | AssertionError | Pass |
| Skipped words keep the existing order policy | Pass | Pass |

This is a historical reproduction of the upstream authors' fix. The upstream project supplied both tests.

## Review a proposed change

Omit --suite-ref to keep the base tests fixed. The guard replaces the selected test directory in each disposable snapshot, including fixtures inside that directory. Choose a directory dedicated to tests. Other files come from the revision under test. The native column runs the head tests on head code. When the test revision already equals head, the guard reuses that run.

The child interpreter puts the snapshot's src and project root first on the import path. Use a fresh environment containing only the required tools and dependencies. Installed packages can fill missing imports. Code runs on the host and can access files and the network. Test IDs appear in reports. Review generated identifiers before sharing.

Each comparison runs at least twice. Use --repeat for more trials and --timeout to set seconds per trial. A stable pass followed by an assertion failure returns 2. Errors, changing results, missing fixed tests and empty discovery can produce exit 3. A native test loss or failure can trigger review (4). A confirmed regression takes priority. A stable fix with no other issues returns 0. Outcomes are keyed by unittest ID. A failure in a subtest counts against its parent.

Add --bisect to search a first-parent history with a single good-to-bad transition. Every selected failing test must reproduce its assertion exception class. A different exception, partial match or missing target blocks the search. Multiple assertions of the same type within a test can look identical.

The pull request workflow runs this comparison for test_cli.py and writes a Markdown job summary. The regression-review artifact holds the reports. Run the full native suite as well to cover newly added functionality.
